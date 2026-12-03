"""Optional free Russian TTS audio generation using edge-tts.

Generates cached MP3 files for Russian letters/words so kids hear native
pronunciation directly inside Anki via ``[sound:filename.mp3]``.
Install with: ``pip install -e ".[tts]"``
"""
import asyncio
import hashlib
from pathlib import Path
from typing import Dict, List

DEFAULT_RU_VOICE = "ru-RU-SvetlanaNeural"


async def _synth_one(
    text: str,
    out_path: Path,
    voice: str,
    rate: str,
    max_retries: int = 3,
) -> bool:
    """Synthesize one clip with retries and atomic rename. Returns True on success."""
    import edge_tts

    tmp_path = out_path.with_suffix(".mp3.tmp")
    for attempt in range(1, max_retries + 1):
        try:
            comm = edge_tts.Communicate(text, voice=voice, rate=rate)
            await comm.save(str(tmp_path))
            if tmp_path.exists() and tmp_path.stat().st_size > 0:
                tmp_path.replace(out_path)
                return True
        except Exception:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            if attempt < max_retries:
                await asyncio.sleep(2 ** (attempt - 1))
    return False


def generate_tts_batch(
    items: List[dict],
    output_dir: str | Path,
    voice: str = DEFAULT_RU_VOICE,
    rate: str = "-10%",
    concurrency: int = 5,
    max_retries: int = 3,
    progress_callback=None,
) -> Dict[str, Path]:
    """Synthesize MP3 audio for items ``[{"key": ..., "text": ...}]``.

    Caches files by key + text/voice hash so unchanged items are not re-fetched.
    Uses bounded concurrency and per-clip retries so large decks (600+ words)
    finish quickly and resume cleanly after any transient network hiccup.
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
    to_generate = []

    for item in items:
        key = item["key"]
        text = (item.get("text") or "").strip()
        if not text:
            continue
        sig = hashlib.sha256(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:8]
        mp3_path = out_dir / f"{key}_{sig}.mp3"
        if mp3_path.exists() and mp3_path.stat().st_size > 0:
            results[key] = mp3_path
        else:
            to_generate.append((key, text, mp3_path))

    if not to_generate:
        if progress_callback and results:
            progress_callback(f"  Audio: all {len(results)} clips already cached.")
        return results

    if progress_callback:
        progress_callback(
            f"Generating {len(to_generate)} Russian audio clips "
            f"({len(results)} cached)..."
        )

    failed: List[str] = []
    done = 0

    async def _run_all():
        nonlocal done
        sem = asyncio.Semaphore(max(1, concurrency))

        async def _worker(key: str, text: str, mp3_path: Path):
            nonlocal done
            async with sem:
                ok = await _synth_one(
                    text, mp3_path, voice=voice, rate=rate, max_retries=max_retries
                )
            done += 1
            if ok:
                results[key] = mp3_path
            else:
                failed.append(text)
            if progress_callback and done % 20 == 0:
                progress_callback(f"  Generated {done}/{len(to_generate)} audio clips...")

        await asyncio.gather(*(_worker(k, t, p) for k, t, p in to_generate))

    asyncio.run(_run_all())

    if failed and progress_callback:
        progress_callback(
            f"[yellow]Warning: {len(failed)} audio clip(s) failed after retries "
            f"(re-run to fill them): {', '.join(failed[:5])}[/yellow]"
        )
    if progress_callback:
        progress_callback(f"  Audio ready: {len(results)} clips.")
    return results
