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


async def _synth_one(text: str, out_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice=voice, rate=rate)
    await comm.save(str(out_path))


def generate_tts_batch(
    items: List[dict],
    output_dir: str | Path,
    voice: str = DEFAULT_RU_VOICE,
    rate: str = "-10%",
    progress_callback=None,
) -> Dict[str, Path]:
    """Synthesize MP3 audio for items ``[{"key": ..., "text": ...}]``.

    Caches files by key + text/voice hash so unchanged items are not re-fetched.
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

    async def _run_all():
        for idx, (key, text, mp3_path) in enumerate(to_generate, start=1):
            await _synth_one(text, mp3_path, voice=voice, rate=rate)
            results[key] = mp3_path
            if progress_callback and idx % 10 == 0:
                progress_callback(f"  Generated {idx}/{len(to_generate)} audio clips...")

    asyncio.run(_run_all())

    if progress_callback:
        progress_callback(f"  Audio ready: {len(results)} clips.")
    return results
