"""Multi-provider card generation pipeline for `thai_anki` (`anthropic`, `agy`, `gemini`).

Delegates LLM calls to `anki_common.llm_providers` while injecting deterministic
`phonetics.py` ground-truth IPA / script-stage / ร-rule flags into every prompt,
validating returned syllable tone labels and required fields, supporting smart
per-provider batching (with partial-batch rescue on retries), and keeping all
SQLite `ThaiCardCache` writes strictly on the main thread.
"""
from __future__ import annotations

import hashlib
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from anki_common import DEFAULT_OPUS_MODEL
from anki_common.json_utils import ensure_list, extract_json
from anki_common.llm_providers import (
    PROVIDER_DEFAULT_BATCH_SIZE,
    ProviderFatalError,
    ProviderOutputBlockedError,
    call_provider_text,
    make_anthropic_client,
    resolve_provider_model,
)

from .card_cache import ThaiCardCache
from .freq_db import WordRecord
from .phonetics import TONE_INFO, analyze_thai
from .script_data import ScriptItem

PROMPTS_DIR = Path(__file__).parent.parent / "prompts" / "thai"
VOCAB_PROMPT_PATH = PROMPTS_DIR / "vocab_prompt_ru.txt"
SCRIPT_PROMPT_PATH = PROMPTS_DIR / "script_prompt_ru.txt"

CARD_ATTEMPTS = 3
VALID_TONES = set(TONE_INFO.keys())

OUTPUT_FILTER_HINT = (
    "\n\nIMPORTANT: Avoid repeating the full target phrase verbatim more than 3 times "
    "across fields; vary wording in components/notes so automated repetition filters do not trip."
)

# Alias kept for backward compatibility
FatalAPIError = ProviderFatalError


def load_prompt_template(kind: str) -> str:
    """Load `vocab` or `script` prompt template text."""
    path = SCRIPT_PROMPT_PATH if kind == "script" else VOCAB_PROMPT_PATH
    if not path.exists():
        raise FileNotFoundError(f"Missing Thai prompt template: {path}")
    return path.read_text(encoding="utf-8")


def prompt_fingerprint(kind: str = "vocab") -> str:
    """First 16 hex chars of SHA-256 of the prompt template."""
    return hashlib.sha256(load_prompt_template(kind).encode("utf-8")).hexdigest()[:16]


def validate_vocab_card(data: dict, expected_thai: Optional[str] = None) -> Optional[str]:
    """Return human-readable validation problem string, or `None` if valid."""
    if not isinstance(data, dict):
        return "card is not a JSON object"
    if not (data.get("russian") or "").strip():
        return "missing 'russian' translation"
    if expected_thai and (data.get("thai") or "").strip() != expected_thai.strip():
        return f"'thai' mismatch ({data.get('thai')!r} != {expected_thai!r})"

    syllables = data.get("syllables")
    if not isinstance(syllables, list) or not syllables:
        return "missing or empty 'syllables' list"
    for idx, syl in enumerate(syllables):
        if not isinstance(syl, dict):
            return f"syllable[{idx}] is not an object"
        tone = (syl.get("tone") or "").strip().lower()
        if tone not in VALID_TONES:
            return f"syllable[{idx}] has invalid tone {tone!r}"

    examples = data.get("examples")
    if not isinstance(examples, list) or len(examples) < 2:
        return "missing 'examples' (need at least 2 sentences)"
    for idx, ex in enumerate(examples):
        if not isinstance(ex, dict) or not (ex.get("th") or "").strip() or not (ex.get("ru") or "").strip():
            return f"example[{idx}] missing 'th' or 'ru'"

    return None


def validate_script_card(data: dict) -> Optional[str]:
    """Validate generated mnemonic + SVG data for a consonant or vowel card."""
    if not isinstance(data, dict):
        return "card is not a JSON object"
    if not (data.get("mnemonic_ru") or "").strip():
        return "missing 'mnemonic_ru'"
    svg = (data.get("svg") or "").strip()
    if svg and ("<svg" not in svg or "</svg>" not in svg):
        return "malformed 'svg' markup"
    return None


def _format_vocab_item_for_prompt(rec: WordRecord) -> str:
    analysis = analyze_thai(rec.thai)
    parts = [
        f"- key: {rec.key}",
        f"thai: {rec.thai}",
        f"kind: {rec.entry_kind}",
        f"level: {rec.level} (stage {rec.stage})",
        f"preferred_speaker: {rec.speaker}",
    ]
    if rec.russian_seed:
        parts.append(f"seed_ru: {rec.russian_seed}")
    if rec.pos:
        parts.append(f"pos: {rec.pos}")
    if rec.notes_seed:
        parts.append(f"note: {rec.notes_seed}")
    parts.append(f"ground_truth: [{analysis.to_prompt_context()}]")
    return " | ".join(parts)


def _format_script_item_for_prompt(item: ScriptItem) -> str:
    return (
        f"- key: {item.key} | glyph: {item.glyph} | type: {item.item_type} | "
        f"name: {item.name_th} | class: {item.consonant_class or 'n/a'} | "
        f"ipa: {item.ipa} | ru_sound: {item.ru_phonetics} | "
        f"twin/lookalike_hint: {item.twin_glyph or 'none'} | "
        f"anchor: {item.anchor_word} ({item.anchor_ru})"
    )


def generate_vocab_batch(
    records: List[WordRecord],
    provider: str = "anthropic",
    model: Optional[str] = DEFAULT_OPUS_MODEL,
    anthropic_client=None,
) -> Tuple[Dict[str, dict], Dict[str, str]]:
    """Generate and validate 1..N vocabulary/phrase cards with partial-batch rescue.

    Returns `(valid_cards_by_key, errors_by_key)`.
    Raises `FatalAPIError` immediately on account/auth/quota/binary errors.
    """
    if not records:
        return {}, {}

    prov, api_model, _ = resolve_provider_model(provider, model)
    template = load_prompt_template("vocab")

    valid_by_key: Dict[str, dict] = {}
    last_errors: Dict[str, str] = {}
    remaining: List[WordRecord] = list(records)
    extra = ""

    for attempt in range(1, CARD_ATTEMPTS + 1):
        if not remaining:
            break

        by_key = {r.key: r for r in remaining}
        by_thai = {r.thai.strip(): r for r in remaining}
        items_block = "\n".join(_format_vocab_item_for_prompt(r) for r in remaining)
        prompt = template.format(items=items_block) + extra
        max_tok = min(16384, 3072 * len(remaining) + 1024)

        try:
            raw_text = call_provider_text(
                prompt,
                provider=prov,
                model=api_model,
                max_tokens=max_tok,
                anthropic_client=anthropic_client,
            )
            parsed = ensure_list(extract_json(raw_text))
            for obj in parsed:
                if not isinstance(obj, dict):
                    continue
                rec = by_key.get((obj.get("key") or "").strip())
                if rec is None:
                    rec = by_thai.get((obj.get("thai") or "").strip())
                if rec is None and len(remaining) == 1 and len(parsed) == 1:
                    rec = remaining[0]
                if rec is None or rec.key in valid_by_key:
                    continue

                for syl in obj.get("syllables") or []:
                    if isinstance(syl, dict) and isinstance(syl.get("tone"), str):
                        syl["tone"] = syl["tone"].strip().lower()
                obj["key"] = rec.key
                obj["thai"] = rec.thai

                problem = validate_vocab_card(obj, expected_thai=rec.thai)
                if problem is None:
                    valid_by_key[rec.key] = obj
                    last_errors.pop(rec.key, None)
                else:
                    last_errors[rec.key] = problem

            for r in remaining:
                if r.key not in valid_by_key and r.key not in last_errors:
                    last_errors[r.key] = "omitted from model batch response"

        except ProviderFatalError:
            raise
        except ProviderOutputBlockedError as bexc:
            extra = OUTPUT_FILTER_HINT
            for r in remaining:
                last_errors[r.key] = str(bexc)
        except Exception as exc:
            for r in remaining:
                last_errors[r.key] = str(exc)

        remaining = [r for r in remaining if r.key not in valid_by_key]
        if remaining and attempt < CARD_ATTEMPTS:
            time.sleep(1.0 * attempt)

    return valid_by_key, last_errors


def generate_single_vocab_card(
    rec: WordRecord,
    model: Optional[str] = DEFAULT_OPUS_MODEL,
    provider: str = "anthropic",
    client=None,
) -> dict:
    """Generate and validate a single vocabulary/phrase card."""
    valid, errors = generate_vocab_batch(
        [rec], provider=provider, model=model, anthropic_client=client
    )
    if rec.key in valid:
        return valid[rec.key]
    reason = errors.get(rec.key, "unknown validation error")
    raise RuntimeError(f"Failed generating {rec.thai!r} after {CARD_ATTEMPTS} attempts: {reason}")


def generate_script_batch(
    items: List[ScriptItem],
    provider: str = "anthropic",
    model: Optional[str] = DEFAULT_OPUS_MODEL,
    client=None,
) -> Dict[str, dict]:
    """Generate mnemonic + SVG visual enrichments for a batch of script items."""
    if not items:
        return {}

    prov, api_model, _ = resolve_provider_model(provider, model)
    template = load_prompt_template("script")
    block = "\n".join(_format_script_item_for_prompt(it) for it in items)
    prompt = template.format(items=block)

    last_err: Optional[Exception] = None
    for attempt in range(1, CARD_ATTEMPTS + 1):
        try:
            raw_text = call_provider_text(
                prompt,
                provider=prov,
                model=api_model,
                max_tokens=8192,
                anthropic_client=client,
            )
            parsed = ensure_list(extract_json(raw_text))
            out: Dict[str, dict] = {}
            for obj in parsed:
                if not isinstance(obj, dict):
                    continue
                k = (obj.get("key") or "").strip()
                if k and validate_script_card(obj) is None:
                    out[k] = obj
            if not out:
                raise ValueError("No valid script mnemonics in batch response")
            return out
        except ProviderFatalError:
            raise
        except Exception as exc:
            last_err = exc
            if attempt < CARD_ATTEMPTS:
                time.sleep(1.0 * attempt)

    raise RuntimeError(f"Failed script batch after {CARD_ATTEMPTS} attempts: {last_err}")


def run_vocab_generation(
    records: List[WordRecord],
    cache: ThaiCardCache,
    provider: str = "anthropic",
    model: Optional[str] = None,
    workers: int = 1,
    batch_size: Optional[int] = None,
    delay: float = 0.0,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Tuple[int, List[str]]:
    """Generate vocabulary/phrase cards into `cache` sequentially or in parallel batches.

    All `cache.store()` calls execute strictly on the main thread.
    Returns `(succeeded_count, failed_thai_list)`.
    """
    if not records:
        return 0, []

    prov, api_model, cache_model = resolve_provider_model(provider, model)
    eff_batch = batch_size if (batch_size and batch_size >= 1) else PROVIDER_DEFAULT_BATCH_SIZE[prov]
    anthropic_client = make_anthropic_client() if prov == "anthropic" else None
    sha = prompt_fingerprint("vocab")

    chunks: List[List[WordRecord]] = [
        records[i : i + eff_batch] for i in range(0, len(records), eff_batch)
    ]
    rec_by_key = {r.key: r for r in records}
    total_items = len(records)
    done_ok = 0
    seen_items = 0
    failed: List[str] = []

    def _store_chunk_outcome(
        chunk: List[WordRecord],
        valid_map: Dict[str, dict],
        err_map: Dict[str, str],
    ) -> None:
        nonlocal done_ok, seen_items
        for r in chunk:
            seen_items += 1
            if r.key in valid_map:
                cache.store(
                    r.key, r.entry_kind, r.thai, valid_map[r.key],
                    model=cache_model, prompt_sha=sha,
                )
                done_ok += 1
                if progress_callback:
                    progress_callback(
                        f"  [{seen_items}/{total_items}] Cached {r.thai} ({r.level}, S{r.stage}) [{cache_model}]"
                    )
            else:
                failed.append(r.thai)
                if progress_callback:
                    reason = err_map.get(r.key, "failed")
                    progress_callback(
                        f"  [red][{seen_items}/{total_items}] Failed {r.thai}: {reason}[/red]"
                    )

    if workers <= 1:
        for idx, chunk in enumerate(chunks, start=1):
            valid_map, err_map = generate_vocab_batch(
                chunk, provider=prov, model=api_model, anthropic_client=anthropic_client
            )
            _store_chunk_outcome(chunk, valid_map, err_map)
            if delay > 0 and idx < len(chunks):
                time.sleep(delay)
        return done_ok, failed

    # Parallel path: feed pool slot-by-slot so Ctrl+C or FatalAPIError starts zero queued tasks
    max_workers = max(1, min(32, int(workers)))
    it = iter(chunks)
    in_flight = {}
    submitted = 0
    fatal_exc: Optional[FatalAPIError] = None

    def _worker_call(chunk: List[WordRecord]) -> Tuple[Dict[str, dict], Dict[str, str]]:
        if delay > 0:
            time.sleep(delay)
        return generate_vocab_batch(
            chunk, provider=prov, model=api_model, anthropic_client=anthropic_client
        )

    executor = ThreadPoolExecutor(max_workers=max_workers)
    try:
        while submitted < max_workers:
            chunk = next(it, None)
            if chunk is None:
                break
            fut = executor.submit(_worker_call, chunk)
            in_flight[fut] = chunk
            submitted += 1

        while in_flight:
            done_futs, _ = wait(list(in_flight.keys()), timeout=1.0, return_when=FIRST_COMPLETED)
            if not done_futs:
                continue

            for fut in done_futs:
                chunk = in_flight.pop(fut)
                try:
                    valid_map, err_map = fut.result()
                    _store_chunk_outcome(chunk, valid_map, err_map)
                except FatalAPIError as fexc:
                    if fatal_exc is None:
                        fatal_exc = fexc
                except Exception as exc:
                    _store_chunk_outcome(chunk, {}, {r.key: str(exc) for r in chunk})

                if fatal_exc is None:
                    nxt = next(it, None)
                    if nxt is not None:
                        nf = executor.submit(_worker_call, nxt)
                        in_flight[nf] = nxt
                        submitted += 1
    except KeyboardInterrupt:
        if progress_callback:
            progress_callback(
                f"[yellow]Interrupted! Waiting for {len(in_flight)} in-flight batch(es) to save...[/yellow]"
            )
        while in_flight:
            done_futs, _ = wait(list(in_flight.keys()), timeout=1.0, return_when=FIRST_COMPLETED)
            for fut in done_futs:
                chunk = in_flight.pop(fut)
                try:
                    valid_map, err_map = fut.result()
                    _store_chunk_outcome(chunk, valid_map, err_map)
                except Exception:
                    for r in chunk:
                        if r.key in rec_by_key:
                            failed.append(r.thai)
        raise
    finally:
        executor.shutdown(wait=False)

    if fatal_exc is not None:
        raise fatal_exc

    return done_ok, failed


def run_script_generation(
    items: List[ScriptItem],
    cache: ThaiCardCache,
    provider: str = "anthropic",
    model: Optional[str] = None,
    batch_size: int = 6,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Tuple[int, List[str]]:
    """Generate SVG & Russian lookalike mnemonics for consonants/vowels in batches."""
    enrichable = [it for it in items if it.item_type in ("consonant", "vowel")]
    if not enrichable:
        return 0, []

    prov, api_model, cache_model = resolve_provider_model(provider, model)
    client = make_anthropic_client() if prov == "anthropic" else None
    sha = prompt_fingerprint("script")
    done_ok = 0
    failed: List[str] = []

    for start in range(0, len(enrichable), batch_size):
        chunk = enrichable[start : start + batch_size]
        try:
            batch_res = generate_script_batch(
                chunk, provider=prov, model=api_model, client=client
            )
            for it in chunk:
                obj = batch_res.get(it.key)
                if obj:
                    cache.store(it.key, "script", it.glyph, obj, model=cache_model, prompt_sha=sha)
                    done_ok += 1
                else:
                    failed.append(it.glyph)
            if progress_callback:
                progress_callback(
                    f"  Script mnemonics [{cache_model}]: cached {min(start + len(chunk), len(enrichable))}/{len(enrichable)}"
                )
        except FatalAPIError:
            raise
        except Exception as exc:
            for it in chunk:
                failed.append(it.glyph)
            if progress_callback:
                progress_callback(f"  [red]Script batch failed: {exc}[/red]")

    return done_ok, failed
