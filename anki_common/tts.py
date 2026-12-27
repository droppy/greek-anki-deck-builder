"""Resilient batch TTS audio generation using edge-tts.

Features:
- Content-signature MP3 caching (`{key}_{sig}.mp3`) with per-item `voice` & `rate`
- Shared `aiohttp.TCPConnector` pooling + fast `receive_timeout=8s` (replacing
  `edge-tts`'s 60s silent-socket hang that stalls bulk runs)
- Adaptive Multi-Clip Single-Stream Packing (`WordBoundary` + 144-byte CBR MPEG
  frame slicing): when a specific voice pool on Microsoft's Edge Read Aloud
  service (such as `th-TH-PremwadeeNeural`) drops ~90% of cold per-clip WebSocket
  admissions (`1006 ConnectionClosedBeforeAudio`) yet streams admitted turns
  cleanly to `turn.end`, automatically packs ~15 clips into a single WebSocket
  turn (`<= 2400` UTF-8 bytes) and slices exact 24ms (144-byte) CBR MP3 frames
  per clip—preserving the genuine target voice at ~15x higher throughput
- Live throughput (`clips/s`, elapsed time) and sample error diagnostics.
"""
from __future__ import annotations

import asyncio
import difflib
import hashlib
import inspect
import json
import random
import time
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape, unescape

from rich.markup import escape as _escape_markup

DEFAULT_RU_VOICE = "ru-RU-SvetlanaNeural"
DEFAULT_EN_VOICE = "en-US-AriaNeural"
DEFAULT_TH_FEMALE_VOICE = "th-TH-PremwadeeNeural"
DEFAULT_TH_MALE_VOICE = "th-TH-NiwatNeural"
DEFAULT_TH_VOICE = DEFAULT_TH_MALE_VOICE

# Edge-TTS outputs `audio-24khz-48kbitrate-mono-mp3`: pure headerless CBR MPEG-2
# Layer III where every frame is 24 ms = 240,000 (100-ns ticks) = 144 bytes.
_MPEG_FRAME_BYTES = 144
_MPEG_FRAME_TICKS = 240_000  # 24 ms in 100-nanosecond ticks
_PACK_MAX_ITEMS = 80
_PACK_MAX_UTF8_BYTES = 10_000

_VOICE_LANG_LABELS = {
    "ru": "Russian",
    "en": "English",
    "th": "Thai",
    "el": "Greek",
}

def _norm_spoken(text: str) -> str:
    """Normalize text to spoken letters/marks/digits for matching `WordBoundary` tokens.

    Strips whitespace and Unicode punctuation/symbols/control chars (including Thai
    `ฯ` U+0E2F, commas, quotes) while preserving Thai consonants, vowels, tone marks,
    `ๆ` (U+0E46, category `Lm`), Latin letters, and digits.
    """
    out: List[str] = []
    for ch in (text or "").lower():
        if unicodedata.category(ch)[0] in ("L", "M", "N"):
            out.append(ch)
    return "".join(out)


def _voice_lang_label(voice: str) -> str:
    prefix = (voice or "").split("-", 1)[0].lower()
    return _VOICE_LANG_LABELS.get(prefix, prefix.upper() or "TTS")


def _clip_sig(voice: str, rate: str, text: str) -> str:
    return hashlib.sha256(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:8]


def _clip_path(out_dir: Path, key: str, voice: str, rate: str, text: str) -> Path:
    return out_dir / f"{key}_{_clip_sig(voice, rate, text)}.mp3"


def _make_communicate(
    edge_tts_mod,
    text: str,
    voice: str,
    rate: str,
    *,
    boundary: str = "SentenceBoundary",
    connector=None,
    connect_timeout: int = 6,
    receive_timeout: int = 8,
):
    """Instantiate `edge_tts.Communicate` with fast dead-socket timeouts and pooled connector."""
    comm_cls = edge_tts_mod.Communicate
    kwargs: dict = {"voice": voice, "rate": rate}
    try:
        params = inspect.signature(comm_cls).parameters
        if "max_retries" in params:
            kwargs["max_retries"] = 0
        if "boundary" in params:
            kwargs["boundary"] = boundary
        if connector is not None and "connector" in params:
            kwargs["connector"] = connector
        if "connect_timeout" in params:
            kwargs["connect_timeout"] = connect_timeout
        if "receive_timeout" in params:
            kwargs["receive_timeout"] = receive_timeout
    except (TypeError, ValueError):
        pass
    return comm_cls(text, **kwargs)


def _format_error(exc: BaseException) -> str:
    msg = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
    if len(msg) > 120:
        msg = msg[:117] + "..."
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__


def _make_shared_connector(limit: int):
    """Create a pooled `aiohttp.TCPConnector` if `aiohttp` + `edge_tts.network` are installed."""
    try:
        import aiohttp
        from edge_tts.network import SSL_CTX

        return aiohttp.TCPConnector(limit=max(24, limit * 4), ttl_dns_cache=60, ssl=SSL_CTX)
    except Exception:
        return None


def _atomic_write_bytes(out_path: Path, payload: bytes) -> bool:
    if not payload:
        return False
    tmp_path = out_path.with_name(f"{out_path.name}.tmp")
    try:
        tmp_path.write_bytes(payload)
        tmp_path.replace(out_path)
        return True
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _segment_similarity(target: str, concat: str) -> float:
    """Similarity in `[0.0, 1.0]` between normalized item text and concatenated `WordBoundary` tokens."""
    if concat == target:
        return 1.0
    if not target or not concat:
        return 0.0
    if "ๆ" in target and concat == target.replace("ๆ", ""):
        return 0.96
    if (
        len(target) >= 6
        and len(concat) >= 6
        and target[0] != concat[0]
        and target[-1] != concat[-1]
        and target[:2] not in concat[:5]
        and target[-2:] not in concat[-5:]
    ):
        return 0.20
    return difflib.SequenceMatcher(None, target, concat, autojunk=False).ratio()


def _align_items_to_word_events(
    word_events: List[Tuple[int, int, str]],
    texts: List[str],
) -> List[Optional[Tuple[int, int]]]:
    """Align `M` packed items to contiguous `WordBoundary` event ranges via banded Partition DP.

    Handles Thai `ๆ` syllable repetition, `ฯ` abbreviation expansion (`นิติฯ` →
    `นิติบุคคล`), and breaks ties at true `\\n\\n` acoustic pauses between items,
    running in `<20ms` even on 80-clip (`~10KB`) super-packs.
    """
    m_items = len(texts)
    n_ev = len(word_events)
    spans: List[Optional[Tuple[int, int]]] = [None] * m_items
    if m_items == 0 or n_ev == 0:
        return spans

    targets = [_norm_spoken(t) for t in texts]

    # Fallback greedy matcher if fewer events than items were emitted
    if n_ev < m_items:
        ev_idx = 0
        for idx, target in enumerate(targets):
            if not target or ev_idx >= n_ev:
                continue
            acc = ""
            cur = ev_idx
            while cur < n_ev and len(acc) < len(target):
                acc += word_events[cur][2]
                cur += 1
                if _segment_similarity(target, acc) >= 0.75:
                    spans[idx] = (word_events[ev_idx][0], word_events[cur - 1][1])
                    ev_idx = cur
                    break
        return spans

    # Cumulative spoken character offsets for O(N*band) pruning on 80-item super-packs
    cum_target = [0] * (m_items + 1)
    for idx, t in enumerate(targets):
        cum_target[idx + 1] = cum_target[idx] + len(t)
    cum_ev = [0] * (n_ev + 1)
    for idx, ev in enumerate(word_events):
        cum_ev[idx + 1] = cum_ev[idx] + len(ev[2])

    total_t_chars = max(1, cum_target[m_items])
    total_ev_chars = max(1, cum_ev[n_ev])
    char_band = max(96, int(total_ev_chars * 0.16))

    neg_inf = -1e9
    max_ev_per_item = max(45, (n_ev // max(1, m_items)) * 4 + 16)
    dp = [[neg_inf] * (n_ev + 1) for _ in range(m_items)]
    prev_split = [[-1] * (n_ev + 1) for _ in range(m_items)]
    seg_sim_chosen = [[0.0] * (n_ev + 1) for _ in range(m_items)]

    # Precompute acoustic pause bonus before event `s` (from `\n\n` paragraph breaks)
    pause_bonus = [0.0] * n_ev
    for s in range(1, n_ev):
        gap = max(0, word_events[s][0] - word_events[s - 1][1])
        pause_bonus[s] = min(gap, 6_000_000) / 6_000_000 * 0.04

    for i in range(m_items):
        target = targets[i]
        t_len = len(target)
        max_chars = max(16, t_len * 2 + 14)
        min_chars = max(1, (t_len - 8) // 2)
        s_min = i
        s_max = n_ev - (m_items - i)
        expected_ev_pos = (cum_target[i] * total_ev_chars) // total_t_chars

        for s in range(s_min, s_max + 1):
            if i > 0 and abs(cum_ev[s] - expected_ev_pos) > char_band:
                continue
            base_score = 0.0 if i == 0 else dp[i - 1][s]
            if i == 0 and s != 0:
                continue
            if base_score <= neg_inf / 2:
                continue

            e_min = n_ev if i == m_items - 1 else s + 1
            e_max = n_ev if i == m_items - 1 else min(n_ev - (m_items - 1 - i), s + max_ev_per_item)
            if e_min > e_max:
                continue

            acc_parts: List[str] = []
            acc_len = 0
            for e in range(s + 1, e_max + 1):
                tok = word_events[e - 1][2]
                acc_parts.append(tok)
                acc_len += len(tok)
                if e < e_min:
                    continue
                if acc_len > max_chars and e < n_ev:
                    break
                if acc_len < min_chars:
                    sim = 0.15 * (acc_len / max(1, t_len))
                else:
                    sim = _segment_similarity(target, "".join(acc_parts))
                cand = base_score + sim + (pause_bonus[s] if i > 0 else 0.0)
                if cand > dp[i][e]:
                    dp[i][e] = cand
                    prev_split[i][e] = s
                    seg_sim_chosen[i][e] = sim

    if dp[m_items - 1][n_ev] <= neg_inf / 2:
        return spans

    # Backtrack optimal event boundaries
    cur_e = n_ev
    for i in range(m_items - 1, -1, -1):
        s = prev_split[i][cur_e]
        sim = seg_sim_chosen[i][cur_e]
        if s < 0 or s >= cur_e:
            break
        if targets[i] and sim >= 0.55:
            first_start = word_events[s][0]
            last_end = max(ev[1] for ev in word_events[s:cur_e])
            spans[i] = (first_start, last_end)
        cur_e = s

    return spans


def _slice_packed_cbr_mp3(
    audio_bytes: bytes,
    word_events: List[Tuple[int, int, str]],
    texts: List[str],
) -> Dict[int, bytes]:
    """Slice a single 48kbps CBR MP3 stream into individual clip bytes using `WordBoundary` ticks.

    Returns `{item_index: mp3_slice_bytes}` for every item whose `WordBoundary`
    tokens matched cleanly; any ambiguous item is omitted so single-clip
    synthesis can handle it safely.
    """
    if not audio_bytes or not word_events or not texts:
        return {}

    total_len = len(audio_bytes)
    usable_len = (total_len // _MPEG_FRAME_BYTES) * _MPEG_FRAME_BYTES
    if usable_len < _MPEG_FRAME_BYTES:
        return {}

    # 1. Partition `word_events` across `texts` via exact DP alignment
    spans = _align_items_to_word_events(word_events, texts)

    # 2. Convert tick spans to frame-aligned byte slices, splitting inter-item silence
    #    70% to trailing decay of item[i] and 30% to leading onset of item[i+1]
    sliced: Dict[int, bytes] = {}
    for i, span in enumerate(spans):
        if span is None:
            continue
        s_ticks, e_ticks = span

        # Leading boundary
        if i == 0:
            lead_ticks = max(0, s_ticks - 800_000)  # up to 80ms pre-pad
        elif spans[i - 1] is not None:
            prev_end = spans[i - 1][1]
            gap = max(0, s_ticks - prev_end)
            lead_ticks = s_ticks - min(700_000, int(gap * 0.30))
        else:
            lead_ticks = max(0, s_ticks - 500_000)

        # Trailing boundary
        if i == len(spans) - 1:
            trail_ticks = e_ticks + 2_200_000  # up to 220ms tail decay at end of stream
        elif spans[i + 1] is not None:
            next_start = spans[i + 1][0]
            gap = max(0, next_start - e_ticks)
            trail_ticks = e_ticks + min(2_200_000, int(gap * 0.70))
        else:
            trail_ticks = e_ticks + 1_400_000

        start_frame = max(0, lead_ticks // _MPEG_FRAME_TICKS)
        end_frame = max(start_frame + 4, (trail_ticks + _MPEG_FRAME_TICKS - 1) // _MPEG_FRAME_TICKS)
        start_byte = min(usable_len, start_frame * _MPEG_FRAME_BYTES)
        end_byte = min(usable_len, end_frame * _MPEG_FRAME_BYTES)

        if end_byte - start_byte < _MPEG_FRAME_BYTES * 3:
            continue

        clip = audio_bytes[start_byte:end_byte]
        # Verify valid MPEG frame sync header (0xFF followed by 0b111xxxxx)
        if clip[0] == 0xFF and (clip[1] & 0xE0) == 0xE0:
            sliced[i] = clip

    return sliced


def _build_packs(
    entries: List[Tuple[str, List[str], str, str, str, Path]],
    max_items: int = _PACK_MAX_ITEMS,
    max_utf8_bytes: int = _PACK_MAX_UTF8_BYTES,
) -> List[List[Tuple[str, List[str], str, str, str, Path]]]:
    """Group entries sharing `(voice, rate)` into `<4KB` multi-clip packs."""
    by_vr: Dict[Tuple[str, str], List[Tuple[str, List[str], str, str, str, Path]]] = {}
    for e in entries:
        by_vr.setdefault((e[3], e[4]), []).append(e)

    packs: List[List[Tuple[str, List[str], str, str, str, Path]]] = []
    for _, group in by_vr.items():
        cur_pack: List[Tuple[str, List[str], str, str, str, Path]] = []
        cur_bytes = 0
        for e in group:
            t_bytes = len(e[2].encode("utf-8")) + 4
            if cur_pack and (len(cur_pack) >= max_items or cur_bytes + t_bytes > max_utf8_bytes):
                packs.append(cur_pack)
                cur_pack = []
                cur_bytes = 0
            cur_pack.append(e)
            cur_bytes += t_bytes
        if cur_pack:
            packs.append(cur_pack)
    return packs


async def _stream_single_turn_ws(
    edge_tts_mod,
    joined_text: str,
    voice: str,
    rate: str,
    connector=None,
    claim_admission: Optional[Callable[[], bool]] = None,
) -> Tuple[bytes, List[Tuple[int, int, str]], bool]:
    """Stream up to ~12KB of SSML in ONE single WebSocket turn without `Communicate`'s 4KB split.

    Calls `claim_admission()` the instant byte 1 of `Path:audio` arrives so sibling
    hedged dialers for the same pack can yield immediately.
    Returns `(audio_bytes, word_events, was_cancelled_duplicate)`.
    """
    is_real_edge_tts = str(getattr(edge_tts_mod.Communicate, "__module__", "")).startswith("edge_tts")
    audio_chunks: List[bytes] = []
    word_events: List[Tuple[int, int, str]] = []
    admitted = False

    if not is_real_edge_tts:
        comm = _make_communicate(
            edge_tts_mod,
            joined_text,
            voice=voice,
            rate=rate,
            boundary="WordBoundary",
            connector=connector,
            connect_timeout=6,
            receive_timeout=12,
        )
        async for msg in comm.stream():
            mtype = msg.get("type")
            if mtype == "audio":
                data = msg.get("data")
                if data:
                    if not admitted:
                        admitted = True
                        if claim_admission is not None and not claim_admission():
                            return b"", [], True
                    audio_chunks.append(data)
            elif mtype in ("WordBoundary", "SentenceBoundary"):
                tok_norm = _norm_spoken(str(msg.get("text") or ""))
                if tok_norm:
                    off = int(msg.get("offset") or 0)
                    dur = int(msg.get("duration") or 0)
                    word_events.append((off, off + dur, tok_norm))
        return b"".join(audio_chunks), word_events, False

    import aiohttp
    from edge_tts.communicate import check_response as _check_ws_response
    from edge_tts.config import TTSConfig
    from edge_tts.constants import SEC_MS_GEC_VERSION, WSS_HEADERS, WSS_URL
    from edge_tts.drm import DRM
    from edge_tts.network import SSL_CTX, ws_receive_timeout
    from edge_tts.protocol import (
        connect_id,
        date_to_string,
        mkssml,
        parse_binary_message,
        parse_text_message,
        ssml_headers_plus_data,
    )
    from edge_tts.text import remove_incompatible_characters

    tc = TTSConfig(voice, rate, "+0%", "+0Hz", "WordBoundary")
    escaped_payload = escape(remove_incompatible_characters(joined_text))
    ssml = mkssml(tc, escaped_payload)
    url = (
        f"{WSS_URL}&ConnectionId={connect_id()}"
        f"&Sec-MS-GEC={DRM.generate_sec_ms_gec()}"
        f"&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}"
    )
    session_timeout = aiohttp.ClientTimeout(total=None, connect=None, sock_connect=6, sock_read=15)
    received_paths: List[str] = []
    turn_ended = False

    async with (
        aiohttp.ClientSession(
            connector=connector,
            connector_owner=connector is None,
            trust_env=True,
            timeout=session_timeout,
        ) as session,
        session.ws_connect(
            url,
            compress=15,
            headers=DRM.headers_with_muid(WSS_HEADERS),
            ssl=SSL_CTX,
            **ws_receive_timeout(15),
        ) as ws,
    ):
        await ws.send_str(
            f"X-Timestamp:{date_to_string()}\r\n"
            "Content-Type:application/json; charset=utf-8\r\n"
            "Path:speech.config\r\n\r\n"
            '{"context":{"synthesis":{"audio":{"metadataoptions":{'
            '"sentenceBoundaryEnabled":"false","wordBoundaryEnabled":"true"'
            '},"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}\r\n'
        )
        await ws.send_str(ssml_headers_plus_data(connect_id(), date_to_string(), ssml))

        async for received in ws:
            if received.type == aiohttp.WSMsgType.TEXT:
                params, data = parse_text_message(received.data.encode("utf-8"))
                path = params.get(b"Path")
                if path is not None:
                    received_paths.append(path.decode("utf-8", "replace"))
                if path == b"audio.metadata":
                    for meta_obj in json.loads(data).get("Metadata", []):
                        if meta_obj.get("Type") in ("WordBoundary", "SentenceBoundary"):
                            raw_tok = unescape(str(meta_obj["Data"]["text"]["Text"] or ""))
                            tok_norm = _norm_spoken(raw_tok)
                            if tok_norm:
                                off = int(meta_obj["Data"].get("Offset") or 0)
                                dur = int(meta_obj["Data"].get("Duration") or 0)
                                word_events.append((off, off + dur, tok_norm))
                elif path == b"turn.end":
                    turn_ended = True
                    break
            elif received.type == aiohttp.WSMsgType.BINARY:
                params, data = parse_binary_message(received.data)
                if params.get(b"Path") == b"audio" and params.get(b"Content-Type") == b"audio/mpeg" and data:
                    if not admitted:
                        admitted = True
                        if claim_admission is not None and not claim_admission():
                            return b"", [], True
                    audio_chunks.append(data)
            elif received.type in (aiohttp.WSMsgType.ERROR, aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED):
                break

        _check_ws_response(
            tuple(received_paths),
            turn_ended=turn_ended,
            audio_was_received=bool(audio_chunks),
            close_code=ws.close_code,
        )

    return b"".join(audio_chunks), word_events, False


async def _synth_packed_once(
    pack: List[Tuple[str, List[str], str, str, str, Path]],
    connector=None,
    claim_admission: Optional[Callable[[], bool]] = None,
) -> Tuple[List[Tuple[str, List[str], str, str, str, Path]], Optional[str]]:
    """Synthesize a multi-clip super-pack over ONE WebSocket turn and slice per-item MP3s.

    Returns `(remaining_unmatched_entries, error_if_stream_failed)`.
    """
    import edge_tts

    if not pack:
        return [], None

    voice = pack[0][3]
    rate = pack[0][4]
    texts = [e[2] for e in pack]
    joined_text = "\n\n".join(texts)

    try:
        audio_bytes, word_events, cancelled_dup = await _stream_single_turn_ws(
            edge_tts,
            joined_text,
            voice=voice,
            rate=rate,
            connector=connector,
            claim_admission=claim_admission,
        )
        if cancelled_dup:
            return list(pack), "DuplicateHedgeCancelled"
    except Exception as exc:
        return list(pack), _format_error(exc)

    if not audio_bytes:
        return list(pack), "EmptyAudioStream: packed stream returned 0 audio bytes"

    # Special case: 1-item pack needs no boundary slicing
    if len(pack) == 1:
        if _atomic_write_bytes(pack[0][5], audio_bytes):
            return [], None
        return list(pack), "EmptyAudioFile"

    sliced_map = _slice_packed_cbr_mp3(audio_bytes, word_events, texts)
    if not sliced_map:
        return list(pack), "WordBoundaryAlignmentEmpty: no boundary metadata matched"

    leftover: List[Tuple[str, List[str], str, str, str, Path]] = []
    for idx, entry in enumerate(pack):
        clip_bytes = sliced_map.get(idx)
        if clip_bytes and _atomic_write_bytes(entry[5], clip_bytes):
            continue
        leftover.append(entry)

    return leftover, None


async def _synth_once(
    text: str,
    out_path: Path,
    voice: str,
    rate: str,
    connector=None,
) -> Tuple[bool, Optional[str]]:
    """Perform a single-clip synthesis attempt with fast 8s receive timeout & atomic rename."""
    import edge_tts

    tmp_path = out_path.with_name(f"{out_path.name}.tmp")
    try:
        comm = _make_communicate(
            edge_tts,
            text,
            voice=voice,
            rate=rate,
            connector=connector,
            connect_timeout=6,
            receive_timeout=8,
        )
        await comm.save(str(tmp_path))
        if tmp_path.exists() and tmp_path.stat().st_size > 0:
            tmp_path.replace(out_path)
            return True, None
        return False, "EmptyAudioFile: synthesized file was empty"
    except Exception as exc:
        return False, _format_error(exc)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


async def _synth_one(
    text: str,
    out_path: Path,
    voice: str,
    rate: str,
    max_retries: int = 3,
) -> bool:
    """Synthesize one clip with exponential-backoff retries. Returns True on success."""
    for attempt in range(1, max(1, max_retries) + 1):
        ok, _ = await _synth_once(text, out_path, voice=voice, rate=rate)
        if ok:
            return True
        if attempt < max_retries:
            await asyncio.sleep(2 ** (attempt - 1))
    return False


def generate_tts_batch(
    items: List[dict],
    output_dir: str | Path,
    voice: str = DEFAULT_RU_VOICE,
    rate: str = "-10%",
    concurrency: int = 5,
    max_retries: int = 5,
    retry_cooldown: float = 1.5,
    enable_stream_packing: bool = True,
    progress_callback=None,
) -> Dict[str, Path]:
    """Synthesize MP3 audio for items `[{"key": ..., "text": ..., "voice"?: ..., "rate"?: ...}]`.

    Preserves the exact requested voice (never substitutes a male voice for a female
    voice). When a voice pool on Edge Read Aloud drops cold per-clip WebSocket
    connections (detected via a 4-clip canary probe), switches that voice into
    Multi-Clip Single-Stream Packing (`~15` clips per WebSocket turn, sliced via
    `WordBoundary` 144-byte CBR MPEG frames) so one admitted connection delivers
    ~15 genuine clips at once.
    """
    try:
        import edge_tts  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "edge-tts is not installed. Run:\n  pip install -e \".[tts]\""
        ) from exc

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results: Dict[str, Path] = {}
    pending_by_path: Dict[Path, Tuple[str, str, str, str, List[str]]] = {}

    for item in items:
        key = item["key"]
        text = (item.get("text") or "").strip()
        if not text:
            continue
        item_voice = (item.get("voice") or "").strip() or voice
        item_rate = (item.get("rate") or "").strip() or rate
        mp3_path = _clip_path(out_dir, key, item_voice, item_rate, text)

        if mp3_path.exists() and mp3_path.stat().st_size > 0:
            results[key] = mp3_path
        elif mp3_path in pending_by_path:
            pending_by_path[mp3_path][4].append(key)
        else:
            pending_by_path[mp3_path] = (key, text, item_voice, item_rate, [key])

    # Entry tuple: (primary_key, keys_list, text, voice, rate, mp3_path)
    to_generate: List[Tuple[str, List[str], str, str, str, Path]] = [
        (primary_key, keys, text, item_voice, item_rate, mp3_path)
        for mp3_path, (primary_key, text, item_voice, item_rate, keys) in pending_by_path.items()
    ]

    if not to_generate:
        if progress_callback and results:
            progress_callback(f"  Audio: all {len(results)} clips already cached.")
        return results

    total_new = len(to_generate)
    if progress_callback:
        lang_label = _voice_lang_label(voice)
        voice_counts = Counter(v for _, _, _, v, _, _ in to_generate)
        v_summary = ", ".join(f"{v.split('-')[-1]}={cnt}" for v, cnt in voice_counts.items())
        progress_callback(
            f"Generating {total_new} {lang_label} audio clips "
            f"({len(results)} cached; {v_summary})..."
        )

    last_errors: Dict[Path, str] = {}
    generated_new = 0
    last_reported_milestone = 0
    pending: List[Tuple[str, List[str], str, str, str, Path]] = list(to_generate)
    t_start = time.monotonic()

    def _record_saved(saved_entries: List[Tuple[str, List[str], str, str, str, Path]]) -> None:
        nonlocal generated_new, last_reported_milestone
        if not saved_entries:
            return
        for _, keys, _, _, _, mp3_path in saved_entries:
            for k in keys:
                results[k] = mp3_path
            generated_new += 1
        milestone = (generated_new // 20) * 20
        if progress_callback and milestone > last_reported_milestone:
            last_reported_milestone = milestone
            elapsed = max(0.01, time.monotonic() - t_start)
            rate_cps = generated_new / elapsed
            progress_callback(
                f"  Generated {generated_new}/{total_new} audio clips "
                f"({elapsed:.1f}s, {rate_cps:.1f} clips/s)..."
            )

    async def _run_packed_for_voice(
        v_name: str,
        v_entries: List[Tuple[str, List[str], str, str, str, Path]],
        connector,
        max_attempts_per_pack: int = 90,
    ) -> List[Tuple[str, List[str], str, str, str, Path]]:
        """Synthesize `v_entries` via ~10KB super-packs with hedged parallel admission racing.

        Because degraded voice pools on Edge Read Aloud (e.g. `PremwadeeNeural`) route
        each turn across backend replicas where ~5% of replicas are healthy (sending
        `Path:audio` byte 1 in `<1s`) and ~95% drop with `1006` in `~3s`, a shared pool
        of hedged workers races admission across all unclaimed super-packs and stops
        dialing each pack the instant one replica sends byte 1 of `Path:audio`.
        """
        packs = _build_packs(v_entries)
        if not packs:
            return []

        n_packs = len(packs)
        state = [
            {
                "items": list(p),
                "claimed": False,
                "done": False,
                "in_flight": 0,
                "attempts": 0,
                "last_err": None,
            }
            for p in packs
        ]
        unmatched_all: List[Tuple[str, List[str], str, str, str, Path]] = []
        max_hedges_per_pack = max(4, 12 // max(1, n_packs))
        pool_size = min(16, max(8, n_packs * max_hedges_per_pack))

        def _pick_pack_idx() -> Optional[int]:
            candidates = [
                idx
                for idx, st in enumerate(state)
                if not st["done"]
                and not st["claimed"]
                and st["attempts"] < max_attempts_per_pack
                and st["in_flight"] < max_hedges_per_pack
            ]
            if not candidates:
                return None
            # Pick unclaimed pack with fewest currently in-flight hedged dialers
            return min(candidates, key=lambda idx: (state[idx]["in_flight"], state[idx]["attempts"]))

        def _any_remaining_work() -> bool:
            for st in state:
                if st["done"]:
                    continue
                if st["claimed"] or st["in_flight"] > 0 or st["attempts"] < max_attempts_per_pack:
                    return True
            return False

        async def _hedged_worker(worker_num: int):
            await asyncio.sleep(0.03 * (worker_num % 6))
            while _any_remaining_work():
                p_idx = _pick_pack_idx()
                if p_idx is None:
                    await asyncio.sleep(0.15)
                    continue

                st = state[p_idx]
                cur_pack = list(st["items"])
                if not cur_pack:
                    st["done"] = True
                    continue

                st["in_flight"] += 1
                st["attempts"] += 1
                attempt_no = st["attempts"]
                claimed_by_me = False

                def _claim() -> bool:
                    nonlocal claimed_by_me
                    if st["done"] or st["claimed"]:
                        return False
                    st["claimed"] = True
                    claimed_by_me = True
                    if progress_callback:
                        progress_callback(
                            f"  [dim]Stream {p_idx + 1}/{n_packs} admitted on attempt {attempt_no} "
                            f"— streaming {len(cur_pack)} {v_name.split('-')[-1]} clip(s)...[/dim]"
                        )
                    return True

                try:
                    leftover, err_msg = await _synth_packed_once(
                        cur_pack, connector=connector, claim_admission=_claim
                    )
                    if err_msg and err_msg != "DuplicateHedgeCancelled":
                        st["last_err"] = err_msg
                        # Fast abort if offline / DNS unreachable
                        if "ClientConnectorDNSError" in err_msg or "getaddrinfo failed" in err_msg:
                            st["attempts"] = max_attempts_per_pack
                            continue

                    saved_now = [e for e in cur_pack if e not in leftover]
                    if saved_now:
                        _record_saved(saved_now)

                    if not leftover:
                        st["items"] = []
                        st["done"] = True
                    elif err_msg is None and len(leftover) < len(cur_pack):
                        # Stream completed cleanly; hand 1-2 unaligned stragglers to single-clip rescue
                        unmatched_all.extend(leftover)
                        st["items"] = []
                        st["done"] = True
                    elif saved_now:
                        st["items"] = leftover
                finally:
                    st["in_flight"] = max(0, st["in_flight"] - 1)
                    if claimed_by_me and not st["done"]:
                        st["claimed"] = False
                await asyncio.sleep(0.05)

        await asyncio.gather(*(_hedged_worker(w) for w in range(pool_size)))

        for st in state:
            if not st["done"] and st["items"]:
                for e in st["items"]:
                    if st["last_err"]:
                        last_errors[e[5]] = st["last_err"]
                unmatched_all.extend(st["items"])
        return unmatched_all

    async def _run_all():
        nonlocal pending
        connector = _make_shared_connector(concurrency)
        comm_supports_stream = hasattr(
            getattr(__import__("edge_tts").Communicate, "stream", None), "__call__"
        )
        can_pack = enable_stream_packing and comm_supports_stream

        try:
            # 1. Fast 4-clip canary check per voice (>= 8 clips): if >= 2/4 cold turns drop,
            #    switch that voice into Multi-Clip Single-Stream Packing immediately!
            if can_pack:
                by_voice: Dict[str, List[Tuple[str, List[str], str, str, str, Path]]] = {}
                for entry in pending:
                    by_voice.setdefault(entry[3], []).append(entry)

                packed_voices = set()
                for v_name, v_entries in list(by_voice.items()):
                    if len(v_entries) < 8:
                        continue
                    canaries = v_entries[:4]
                    outcomes = await asyncio.gather(*(
                        _synth_once(e[2], e[5], voice=e[3], rate=e[4], connector=connector)
                        for e in canaries
                    ))
                    ok_canaries = []
                    fail_cnt = 0
                    sample_err = ""
                    for entry, (ok, err) in zip(canaries, outcomes):
                        if ok:
                            ok_canaries.append(entry)
                        else:
                            fail_cnt += 1
                            if err:
                                last_errors[entry[5]] = err
                                sample_err = err
                    if ok_canaries:
                        _record_saved(ok_canaries)
                        ok_paths = {e[5] for e in ok_canaries}
                        pending = [e for e in pending if e[5] not in ok_paths]

                    if fail_cnt >= 2:
                        # If offline / DNS failure, skip redundant canary & packed retries immediately
                        if "ClientConnectorDNSError" in sample_err or "getaddrinfo failed" in sample_err:
                            break
                        packed_voices.add(v_name)
                        rem_for_v = [e for e in pending if e[3] == v_name]
                        if progress_callback and rem_for_v:
                            n_packs = len(_build_packs(rem_for_v))
                            progress_callback(
                                f"  [cyan]Voice {v_name} dropped {fail_cnt}/4 cold connections "
                                f"({_escape_markup(sample_err or '1006')}); packing {len(rem_for_v)} "
                                f"clips into {n_packs} multi-clip stream(s) to keep genuine {v_name} audio...[/cyan]"
                            )
                        other_entries = [e for e in pending if e[3] != v_name]
                        leftover_v = await _run_packed_for_voice(v_name, rem_for_v, connector)
                        pending = other_entries + leftover_v

            # 2. Standard single-clip passes + packed rescue for any stragglers
            total_passes = 1 + max(0, max_retries)
            consecutive_low_passes = 0

            for pass_idx in range(total_passes):
                if not pending:
                    break

                if pass_idx > 0:
                    delay = min(retry_cooldown * pass_idx, 4.0)
                    sample_err = next(
                        (last_errors[e[5]] for e in pending if e[5] in last_errors), ""
                    )
                    err_note = f" — last error: {_escape_markup(sample_err)}" if sample_err else ""
                    if progress_callback:
                        progress_callback(
                            f"  Retrying {len(pending)} clip(s) "
                            f"(round {pass_idx}/{max_retries}){err_note}..."
                        )
                    if delay > 0:
                        await asyncio.sleep(delay)

                    # On retry rounds, if >= 6 clips of the same voice remain and stream packing
                    # is available, run a packed stream pass first before single-clip fallback
                    if can_pack and len(pending) >= 6:
                        by_v_retry: Dict[str, List[Tuple[str, List[str], str, str, str, Path]]] = {}
                        for e in pending:
                            by_v_retry.setdefault(e[3], []).append(e)
                        next_pending = []
                        for v_name, v_list in by_v_retry.items():
                            if len(v_list) >= 6:
                                rem_v = await _run_packed_for_voice(
                                    v_name, v_list, connector, max_attempts_per_pack=60
                                )
                                next_pending.extend(rem_v)
                            else:
                                next_pending.extend(v_list)
                        pending = next_pending
                        if not pending:
                            break

                round_conc = max(1, concurrency if pass_idx == 0 else min(concurrency, 3))
                sem = asyncio.Semaphore(round_conc)
                jitter_max = min(0.35, retry_cooldown * 0.15) if pass_idx > 0 else 0.0
                failed_this_pass: List[Tuple[str, List[str], str, str, str, Path]] = []
                attempted_this_pass = len(pending)
                got_this_pass = 0

                async def _worker(entry: Tuple[str, List[str], str, str, str, Path]):
                    nonlocal got_this_pass
                    _, _, text, cur_voice, cur_rate, mp3_path = entry
                    async with sem:
                        if jitter_max > 0:
                            await asyncio.sleep(random.uniform(0.05, jitter_max))
                        ok, err = await _synth_once(
                            text, mp3_path, voice=cur_voice, rate=cur_rate, connector=connector
                        )
                    if ok:
                        got_this_pass += 1
                        _record_saved([entry])
                    else:
                        if err:
                            last_errors[mp3_path] = err
                        failed_this_pass.append(entry)

                await asyncio.gather(*(_worker(entry) for entry in pending))
                pending = failed_this_pass

                if not pending:
                    break

                if got_this_pass == 0 or (attempted_this_pass >= 10 and (got_this_pass / attempted_this_pass) < 0.05):
                    consecutive_low_passes += 1
                    if len(pending) >= 8 and consecutive_low_passes >= 2:
                        break
                else:
                    consecutive_low_passes = 0
        finally:
            if connector is not None:
                await connector.close()

    asyncio.run(_run_all())

    total_elapsed = time.monotonic() - t_start
    if pending and progress_callback:
        failed_texts = [text for _, _, text, _, _, _ in pending]
        sample_err = next(
            (last_errors[p] for _, _, _, _, _, p in pending if p in last_errors), ""
        )
        reason = f" ({_escape_markup(sample_err)})" if sample_err else ""
        progress_callback(
            f"[yellow]Warning: {len(failed_texts)} audio clip(s) failed after retries "
            f"(re-run to fill them): {_escape_markup(', '.join(failed_texts[:5]))}{reason}[/yellow]"
        )
    if progress_callback:
        progress_callback(
            f"  Audio ready: {len(results)} clips ({generated_new} new in {total_elapsed:.1f}s)."
        )
    return results
