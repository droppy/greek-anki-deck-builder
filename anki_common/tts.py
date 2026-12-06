"""Optional free Russian TTS audio generation using edge-tts.

Generates cached MP3 files for Russian letters/words so kids hear native
pronunciation directly inside Anki via ``[sound:filename.mp3]``.
Install with: ``pip install -e ".[tts]"``
"""
import asyncio
import hashlib
import inspect
import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rich.markup import escape as _escape_markup

DEFAULT_RU_VOICE = "ru-RU-SvetlanaNeural"
DEFAULT_EN_VOICE = "en-US-AriaNeural"

_VOICE_LANG_LABELS = {
    "ru": "Russian",
    "en": "English",
    "th": "Thai",
    "el": "Greek",
}


def _voice_lang_label(voice: str) -> str:
    prefix = (voice or "").split("-", 1)[0].lower()
    return _VOICE_LANG_LABELS.get(prefix, prefix.upper() or "TTS")


def _make_communicate(edge_tts_mod, text: str, voice: str, rate: str):
    """Instantiate ``edge_tts.Communicate`` with internal retries disabled when supported.

    ``edge-tts >= 7.4`` retries ``ConnectionClosedBeforeAudio`` internally by default,
    which compounds with caller retries and holds concurrency slots during bursts.
    Controlling retries in one place lets batch rounds release slots and cool down.
    """
    comm_cls = edge_tts_mod.Communicate
    kwargs = {"voice": voice, "rate": rate}
    try:
        if "max_retries" in inspect.signature(comm_cls).parameters:
            kwargs["max_retries"] = 0
    except (TypeError, ValueError):
        pass
    return comm_cls(text, **kwargs)


def _format_error(exc: BaseException) -> str:
    msg = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
    if len(msg) > 120:
        msg = msg[:117] + "..."
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__


async def _synth_once(
    text: str,
    out_path: Path,
    voice: str,
    rate: str,
) -> Tuple[bool, Optional[str]]:
    """Perform a single synthesis attempt with atomic rename."""
    import edge_tts

    tmp_path = out_path.with_name(f"{out_path.name}.tmp")
    try:
        comm = _make_communicate(edge_tts, text, voice=voice, rate=rate)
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
    max_retries: int = 10,
    retry_cooldown: float = 2.0,
    progress_callback=None,
) -> Dict[str, Path]:
    """Synthesize MP3 audio for items ``[{"key": ..., "text": ...}]``.

    Caches files by key + text/voice hash so unchanged items are not re-fetched.
    Microsoft's free Edge TTS endpoint frequently drops cold multi-word phrases
    around ~3s with WebSocket close code 1006 (``ConnectionClosedBeforeAudio``)
    while warming server-side synthesis. Rather than hammering a failing clip
    in a tight inline loop while holding a semaphore slot, failed clips are
    deferred to cooldown retry rounds with progressively lower concurrency.
    Returns ``{key: Path}``.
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
    # Deduplicate by target path so identical items never race on the same .tmp file
    pending_by_path: Dict[Path, Tuple[str, List[str]]] = {}

    for item in items:
        key = item["key"]
        text = (item.get("text") or "").strip()
        if not text:
            continue
        sig = hashlib.sha256(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:8]
        mp3_path = out_dir / f"{key}_{sig}.mp3"
        if mp3_path.exists() and mp3_path.stat().st_size > 0:
            results[key] = mp3_path
        elif mp3_path in pending_by_path:
            pending_by_path[mp3_path][1].append(key)
        else:
            pending_by_path[mp3_path] = (text, [key])

    to_generate: List[Tuple[List[str], str, Path]] = [
        (keys, text, mp3_path) for mp3_path, (text, keys) in pending_by_path.items()
    ]

    if not to_generate:
        if progress_callback and results:
            progress_callback(f"  Audio: all {len(results)} clips already cached.")
        return results

    total_new = len(to_generate)
    if progress_callback:
        lang_label = _voice_lang_label(voice)
        progress_callback(
            f"Generating {total_new} {lang_label} audio clips "
            f"({len(results)} cached)..."
        )

    last_errors: Dict[Path, str] = {}
    generated_new = 0
    pending: List[Tuple[List[str], str, Path]] = list(to_generate)

    async def _run_all():
        nonlocal generated_new, pending
        total_passes = 1 + max(0, max_retries)
        consecutive_zero_passes = 0

        for pass_idx in range(total_passes):
            if not pending:
                break

            if pass_idx > 0:
                delay = min(retry_cooldown * pass_idx, 6.0)
                if progress_callback:
                    progress_callback(
                        f"  Retrying {len(pending)} clip(s) "
                        f"(round {pass_idx}/{max_retries})..."
                    )
                if delay > 0:
                    await asyncio.sleep(delay)

            if pass_idx == 0:
                round_conc = max(1, concurrency)
            elif pass_idx <= 2:
                round_conc = max(1, min(concurrency, 3))
            elif pass_idx <= 4:
                round_conc = max(1, min(concurrency, 2))
            else:
                round_conc = 1

            sem = asyncio.Semaphore(round_conc)
            jitter_max = min(0.4, retry_cooldown * 0.15) if pass_idx > 0 else 0.0
            failed_this_pass: List[Tuple[List[str], str, Path]] = []
            got_this_pass = 0

            async def _worker(entry: Tuple[List[str], str, Path]):
                nonlocal generated_new, got_this_pass
                keys, text, mp3_path = entry
                async with sem:
                    if jitter_max > 0:
                        await asyncio.sleep(random.uniform(0.05, jitter_max))
                    ok, err = await _synth_once(text, mp3_path, voice=voice, rate=rate)
                if ok:
                    for k in keys:
                        results[k] = mp3_path
                    generated_new += 1
                    got_this_pass += 1
                    if progress_callback and generated_new % 20 == 0:
                        progress_callback(
                            f"  Generated {generated_new}/{total_new} audio clips..."
                        )
                else:
                    if err:
                        last_errors[mp3_path] = err
                    failed_this_pass.append(entry)

            await asyncio.gather(*(_worker(entry) for entry in pending))
            pending = failed_this_pass

            if got_this_pass == 0:
                consecutive_zero_passes += 1
                # Bail out early if the endpoint/network is completely unreachable
                # across a sizable batch rather than burning all retry rounds offline.
                if len(pending) >= 8 and consecutive_zero_passes >= 3:
                    break
            else:
                consecutive_zero_passes = 0

    asyncio.run(_run_all())

    if pending and progress_callback:
        failed_texts = [text for _, text, _ in pending]
        sample_err = next(
            (last_errors[p] for _, _, p in pending if p in last_errors), ""
        )
        reason = f" ({_escape_markup(sample_err)})" if sample_err else ""
        progress_callback(
            f"[yellow]Warning: {len(failed_texts)} audio clip(s) failed after retries "
            f"(re-run to fill them): {_escape_markup(', '.join(failed_texts[:5]))}{reason}[/yellow]"
        )
    if progress_callback:
        progress_callback(f"  Audio ready: {len(results)} clips.")
    return results
