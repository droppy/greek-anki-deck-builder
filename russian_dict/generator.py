"""Claude API for Russian vocabulary card generation."""
import json
import time
from pathlib import Path
from typing import Dict, List, Optional

from anthropic import Anthropic

from anki_common.auth import KEYRING_SERVICE, KEYRING_USERNAME, get_api_key
from anki_common.json_utils import (
    TruncatedResponseError,
    check_response_complete,
    extract_json as _extract_json,
    extract_response_text,
)
from .cache import DictCache
from .config import DEFAULT_MODEL, WORD_PROMPT_PATH
from .grammar_presets import GRAMMAR_PRESETS
from .vocabulary import RussianWord

# 6 words/batch keeps concrete SVG-heavy batches well under max_tokens=16384
# even with adaptive thinking tokens on Sonnet 5.5+.
BATCH_SIZE = 6
GENDER_DESCRIPTIONS = {"boy": "boy", "girl": "girl", "neutral": "child"}


def _load_template(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path.resolve()}")
    return path.read_text(encoding="utf-8")


def generate_words_batch(
    words: List[RussianWord],
    age: int,
    gender: str,
    model: str = DEFAULT_MODEL,
    api_key: Optional[str] = None,
    progress_callback=None,
) -> List[dict]:
    resolved_key = api_key or get_api_key()
    if not resolved_key:
        raise RuntimeError(
            "No API key found. Set one with:\n"
            "  python -m russian_dict set-key\n"
            "Or set ANTHROPIC_API_KEY env var."
        )
    client = Anthropic(api_key=resolved_key)
    template = _load_template(WORD_PROMPT_PATH)

    words_json = json.dumps(
        [{"word": w.russian, "english_hint": w.english, "pos": w.pos, "theme": w.theme}
         for w in words],
        ensure_ascii=False,
    )
    prompt = (
        template.replace("{age}", str(age))
        .replace("{gender_desc}", GENDER_DESCRIPTIONS.get(gender, "child"))
        .replace("{words}", words_json)
    )
    response = client.messages.create(
        model=model, max_tokens=16384,
        messages=[{"role": "user", "content": prompt}],
    )
    try:
        check_response_complete(response)
    except TruncatedResponseError:
        if len(words) <= 1:
            raise
        mid = len(words) // 2
        if progress_callback:
            progress_callback(
                f"[yellow]Batch of {len(words)} hit max_tokens — splitting into {mid} + {len(words) - mid}...[/yellow]"
            )
        left = generate_words_batch(
            words[:mid], age, gender, model=model, api_key=resolved_key,
            progress_callback=progress_callback,
        )
        right = generate_words_batch(
            words[mid:], age, gender, model=model, api_key=resolved_key,
            progress_callback=progress_callback,
        )
        return left + right

    results = _extract_json(extract_response_text(response))
    if isinstance(results, dict):
        results = [results]
    if not isinstance(results, list):
        raise ValueError(f"Expected JSON array, got {type(results).__name__}")
    return results


def sync_grammar_presets(
    words: List[RussianWord],
    age: int,
    gender: str,
    cache: DictCache,
    cached: Dict[str, dict],
    progress_callback=None,
) -> None:
    """Always sync hand-written grammar presets into cache (local & free).

    Ensures edits to ``grammar_presets.py`` take effect on the next build
    without needing to wipe the SQLite cache.
    """
    for w in words:
        if w.pos != "grammar":
            continue
        preset = GRAMMAR_PRESETS.get(w.key)
        if preset is None:
            if progress_callback:
                progress_callback(f"[yellow]No preset for grammar entry {w.russian!r}, skipping[/yellow]")
            continue
        cache.store(
            word=w.russian, age=age, gender=gender,
            translation=preset["translation"],
            model="hand-written",
            example_ru=preset.get("example_ru"),
            example_en=preset.get("example_en"),
            mnemonic=preset.get("mnemonic"),
            svg_content=preset.get("svg") or "",
        )
        cached[w.key] = cache.get(w.key, age, gender)


def generate_words(
    words: List[RussianWord],
    age: int,
    gender: str,
    cache: DictCache,
    model: str = DEFAULT_MODEL,
    api_key: Optional[str] = None,
    delay: float = 1.0,
    force: bool = False,
    progress_callback=None,
) -> Dict[str, dict]:
    if force:
        cached: Dict[str, dict] = {}
        uncached = list(words)
    else:
        cached = cache.get_batch([w.russian for w in words], age, gender)
        uncached = [w for w in words if w.key not in cached]

    # Grammar concept cards: hand-written content from GRAMMAR_PRESETS, always synced.
    sync_grammar_presets(words, age, gender, cache, cached, progress_callback=progress_callback)
    uncached = [w for w in uncached if w.pos != "grammar"]

    if progress_callback:
        if force:
            progress_callback(f"[dim]force refresh: regenerating {len(uncached)} words via API[/dim]")
        else:
            progress_callback(f"[dim]{len(cached)} cached, {len(uncached)} to generate via API[/dim]")

    for i in range(0, len(uncached), BATCH_SIZE):
        batch = uncached[i:i + BATCH_SIZE]
        if progress_callback:
            progress_callback(
                f"Generating batch {i // BATCH_SIZE + 1}"
                f"/{(len(uncached) + BATCH_SIZE - 1) // BATCH_SIZE}..."
            )

        results = generate_words_batch(
            batch, age, gender, model=model, api_key=api_key,
            progress_callback=progress_callback,
        )

        word_map = {w.russian.lower(): w for w in batch}
        matched = set()
        for item in results:
            word_str = (item.get("word") or "").strip().lower()
            w = word_map.get(word_str)
            if w is None:
                if progress_callback:
                    progress_callback(
                        f"[yellow]Warning: unmatched word {word_str!r} in API response[/yellow]"
                    )
                continue
            cache.store(
                word=w.russian, age=age, gender=gender,
                translation=item.get("translation", w.english),
                model=model,
                example_ru=item.get("example_ru"),
                example_en=item.get("example_en"),
                mnemonic=item.get("mnemonic"),
                svg_content=item.get("svg") or "",
            )
            cached[w.key] = cache.get(w.key, age, gender)
            matched.add(w.key)

        missing_words = [w.russian for w in batch if w.key not in matched]
        if missing_words and progress_callback:
            progress_callback(
                f"[yellow]Warning: {len(missing_words)} word(s) missing from API response: "
                f"{', '.join(missing_words[:5])}[/yellow]"
            )

        if i + BATCH_SIZE < len(uncached):
            time.sleep(delay)

    return cached
