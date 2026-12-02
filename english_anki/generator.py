"""Claude API integration for C1+ English card generation."""
import hashlib
import html
import json
import os
import re
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import anthropic
import keyring
from anthropic import Anthropic

from .card_cache import CardCache
from .config import DEFAULT_LANG, DEFAULT_MODEL, get_prompt_path
from .normalizer import normalize_english

KEYRING_SERVICE = "greek-anki"
KEYRING_USERNAME = "anthropic-api-key"
BATCH_SIZE = 8  # C1 cards are detailed, keep batches smaller

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


def get_api_key() -> Optional[str]:
    key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
    return key or os.environ.get("ANTHROPIC_API_KEY")


def store_api_key(key: str) -> None:
    keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, key)


def delete_api_key() -> None:
    try:
        keyring.delete_password(KEYRING_SERVICE, KEYRING_USERNAME)
    except keyring.errors.PasswordDeleteError:
        pass


def _extract_json(text: str) -> object:
    m = _JSON_FENCE_RE.search(text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    for open_ch, close_ch in [("[", "]"), ("{", "}")]:
        start = text.find(open_ch)
        if start != -1:
            depth = 0
            for i in range(start, len(text)):
                if text[i] == open_ch:
                    depth += 1
                elif text[i] == close_ch:
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(text[start:i + 1])
                        except json.JSONDecodeError:
                            break
    raise ValueError(f"Could not extract JSON:\n{text[:500]}")


def _load_template(lang: str = DEFAULT_LANG) -> str:
    path = get_prompt_path(lang)
    return path.read_text(encoding="utf-8")


def prompt_fingerprint(lang: str = DEFAULT_LANG) -> str:
    """Short hash of the prompt template. Stored with each card: any edit to the
    template makes every card made from the old text count as stale."""
    return hashlib.sha256(_load_template(lang).encode("utf-8")).hexdigest()[:16]


class FatalAPIError(RuntimeError):
    """The API refused a request in a way every further request would repeat
    (spend limit, credit, auth, unknown model), so the run should stop."""


def _is_output_blocked(error: BaseException) -> bool:
    """The API's output filter stopped the response ("Output blocked by content
    filtering policy"). This is about one word's generated text, not the account."""
    return isinstance(error, anthropic.APIStatusError) and "content filtering" in str(error).lower()


def _is_fatal(error: BaseException) -> bool:
    # Every request in a run is the same shape except the word, so a 400/401/
    # 403/404 is about the account or the config -- with one exception: an
    # output-filter block is about that word's generated text. (Observed with
    # HTTP 200 mid-stream, but its type is invalid_request_error, so exclude it
    # explicitly rather than let one idiom kill a whole run.) The spend-limit
    # error that ended a 2026-09-18 run arrived as a 400.
    return (isinstance(error, anthropic.APIStatusError)
            and error.status_code in (400, 401, 403, 404)
            and not _is_output_blocked(error))


@dataclass
class GeneratedCard:
    """Structured card data returned by Claude."""

    word: str
    definition_native: str  # Russian, Thai, or any native language
    definition_en: str
    part_of_speech: str
    register: str
    examples: List[dict]
    collocations: List[str]
    synonyms: List[dict]
    usage_note: str
    pronunciation: str = ""
    morphology: str = ""
    native_trap: str = ""  # Common error for this L1 speaker
    cultural_note: str = ""

    # Rendered HTML fields
    definition_html: str = ""
    example_html: str = ""
    collocations_html: str = ""
    synonyms_html: str = ""
    register_html: str = ""

    _raw_data: dict = field(default_factory=dict, repr=False)
    _usage: dict = field(default_factory=dict, repr=False)

    def render_fields(self):
        """Convert structured data into HTML fields for Anki."""
        esc = html.escape

        # Definition: native translation + trap/cultural + English definition
        self.definition_html = f"<div>{esc(self.definition_native)}</div>"
        if self.native_trap:
            self.definition_html += (
                f"<div style='font-size:14px;color:#c0855a;margin-top:4px'>"
                f"\u26a0\ufe0f {esc(self.native_trap)}</div>"
            )
        if self.cultural_note:
            self.definition_html += (
                f"<div style='font-size:14px;color:#5b8db8;margin-top:4px'>"
                f"\U0001f4d6 {esc(self.cultural_note)}</div>"
            )
        self.definition_html += (
            f"<div style='color:#777;font-size:16px;margin-top:4px'>{esc(self.definition_en)}</div>"
        )

        # Collocations field repurposed for pronunciation + morphology (answer-side only)
        extras = []
        if self.pronunciation:
            extras.append(
                f"<div style='color:#999;font-size:15px;font-family:monospace'>"
                f"{esc(self.pronunciation)}</div>"
            )
        if self.morphology:
            extras.append(
                f"<div style='color:#888;font-size:13px;font-style:italic'>"
                f"{esc(self.morphology)}</div>"
            )
        self.collocations_html = "\n".join(extras)

        # Examples -- graded ladder (age 5-7 / 8-11 / 12-16 / real life) + register tag.
        # Cards cached before the graded prompt carry no "level"; they skip the chip.
        lines = []
        for ex in self.examples:
            level = ex.get("level", "")
            level_tag = (
                f"<span style='color:#8a8a8a;font-size:11px;letter-spacing:0.5px;"
                f"text-transform:uppercase'>{esc(level)}</span><br>"
            ) if level else ""
            reg = ex.get("register", "")
            reg_tag = f" <span style='color:#999;font-size:12px'>[{esc(reg)}]</span>" if reg else ""
            # Optional native-language rendering of the same sentence (Thai deck).
            # Unquoted CSS family names on purpose: the style attribute is single-quoted.
            translation = next(
                (ex[k] for k in ("th", "ru", "native") if ex.get(k)), ""
            )
            trans_html = (
                f"<div style='font-family:Leelawadee UI,Noto Sans Thai,Tahoma,sans-serif;"
                f"color:#5f8a76;font-size:14px;margin-top:3px'>{esc(translation)}</div>"
            ) if translation else ""
            lines.append(
                f"<div style='margin-bottom:10px'>{level_tag}"
                f"{esc(ex.get('en', ''))}{reg_tag}{trans_html}</div>"
            )
        self.example_html = "\n".join(lines)

        # Synonyms with distinctions
        if self.synonyms:
            syn_lines = []
            for s in self.synonyms:
                syn_lines.append(
                    f"<b>{esc(s.get('word', ''))}</b> — "
                    f"<span style='color:#666'>{esc(s.get('distinction', ''))}</span>"
                )
            self.synonyms_html = "<br>".join(syn_lines)

        # Register — trap/cultural moved into Definition; this field is now empty
        self.register_html = ""

    def to_note_dict(self) -> dict:
        if not self.definition_html:
            self.render_fields()
        return {
            "word": self.word,
            "definition": self.definition_html,
            "example": self.example_html,
            "collocations": self.collocations_html,
            "synonyms": self.synonyms_html,
            "register": self.register_html,
        }


def _dict_to_card(data: dict) -> GeneratedCard:
    # Pick native-language definition: try definition_ru, definition_th, etc.
    definition_native = ""
    for key in ("definition_ru", "definition_th", "definition_native"):
        if data.get(key):
            definition_native = data[key]
            break

    card = GeneratedCard(
        word=data.get("word", ""),
        definition_native=definition_native,
        definition_en=data.get("definition_en", ""),
        part_of_speech=data.get("part_of_speech", ""),
        register=data.get("register", ""),
        examples=data.get("examples", []),
        collocations=data.get("collocations", []),
        synonyms=data.get("synonyms", []),
        usage_note=data.get("usage_note", ""),
        pronunciation=data.get("pronunciation", ""),
        morphology=data.get("morphology", ""),
        native_trap=data.get("thai_trap", "") or data.get("native_trap", ""),
        cultural_note=data.get("cultural_note", ""),
    )
    card._raw_data = data
    card.render_fields()
    return card


def _make_client(api_key: Optional[str] = None, **client_kwargs) -> Anthropic:
    resolved_key = api_key or get_api_key()
    if not resolved_key:
        raise RuntimeError(
            "No API key found. Set one with:\n"
            "  python -m english_anki set-key\n"
            "Or set ANTHROPIC_API_KEY env var."
        )
    return Anthropic(api_key=resolved_key, **client_kwargs)


def generate_cards_batch(
    words: List[str],
    model: str = DEFAULT_MODEL,
    api_key: Optional[str] = None,
    lang: str = DEFAULT_LANG,
    client: Optional[Anthropic] = None,
    extra_instructions: str = "",
) -> List[dict]:
    """Generate cards for a batch of words via Claude API.

    extra_instructions is appended after the template. It is a per-request tweak
    (e.g. OUTPUT_FILTER_HINT) and deliberately NOT part of prompt_fingerprint.
    """
    client = client or _make_client(api_key)
    template = _load_template(lang)

    words_json = json.dumps(
        [{"word": w} for w in words], ensure_ascii=False
    )
    prompt = template.replace("{words}", words_json).replace("{{", "{").replace("}}", "}")
    prompt += extra_instructions

    # Use streaming to avoid 10-minute timeout with large max_tokens
    raw = ""
    with client.messages.stream(
        model=model, max_tokens=32000,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        for text in stream.text_stream:
            raw += text
    raw = raw.strip()
    results = _extract_json(raw)
    if isinstance(results, dict):
        # Claude sometimes returns a single object instead of an array
        results = [results]
    if not isinstance(results, list):
        raise ValueError(f"Expected JSON array, got {type(results).__name__}")
    return results


CARD_ATTEMPTS = 3

# Appended on retry after an output-filter block. Found 2026-09-18 on "the apple
# doesn't fall far from the tree": blocked 5/5 times in both languages, always
# while the collocations list was writing the 8-word idiom out yet again (it
# also appears in all 4 examples, ~10 verbatim copies per card). With this hint
# collocations became "as they say, …" and 6/6 passed. Applied only on retry,
# never in the template, so the prompt fingerprint -- and every other card --
# is untouched.
OUTPUT_FILTER_HINT = (
    '\n\nNote for this entry: in "collocations" do NOT write the whole word or phrase '
    'out again; write only the words around it and put "…" where it goes '
    '(e.g. "as they say, …").'
)


def _card_problem(data: object) -> Optional[str]:
    """Why a generated card is unusable, or None if it is fine."""
    if not isinstance(data, dict):
        return "result is not a JSON object"
    if not data.get("definition_en"):
        return "no definition_en"
    if not any(data.get(k) for k in ("definition_ru", "definition_th", "definition_native")):
        return "no native-language definition"
    examples = data.get("examples")
    if not isinstance(examples, list) or not examples:
        return "no examples"
    if not all(isinstance(e, dict) and e.get("en") for e in examples):
        return "an example has no English sentence"
    return None


def generate_card(
    word: str,
    model: str = DEFAULT_MODEL,
    api_key: Optional[str] = None,
    lang: str = DEFAULT_LANG,
    client: Optional[Anthropic] = None,
) -> GeneratedCard:
    """Generate a single card (for preview/add commands).

    Claude occasionally drops a required key -- observed: a card with no
    "examples" at all. Such a card is retried, and raised if it never comes back
    whole, rather than returned: under --refresh it would otherwise overwrite a
    good cached card with a broken one.
    """
    problem = "no result returned"
    hint = ""
    for attempt in range(CARD_ATTEMPTS):
        try:
            results = generate_cards_batch(
                [word], model=model, api_key=api_key, lang=lang, client=client,
                extra_instructions=hint,
            )
        except anthropic.APIStatusError as e:
            # Output-filter blocks repeat deterministically for the same prompt,
            # so retry with the hint rather than asking the same thing again.
            if not _is_output_blocked(e) or attempt == CARD_ATTEMPTS - 1:
                raise
            hint = OUTPUT_FILTER_HINT
            continue
        problem = _card_problem(results[0]) if results else "no result returned"
        if problem is None:
            return _dict_to_card(results[0])
    raise ValueError(f"unusable card after {CARD_ATTEMPTS} attempts: {problem}")


def generate_card_cached(
    word: str,
    cache: CardCache,
    model: str = DEFAULT_MODEL,
    force: bool = False,
    lang: str = DEFAULT_LANG,
) -> GeneratedCard:
    """Generate a card, using cache if available."""
    if not force:
        data = cache.get(word)
        if data is not None:
            return _dict_to_card(data)

    card = generate_card(word, model=model, lang=lang)
    cache.store(word, card._raw_data, model=model, prompt_sha=prompt_fingerprint(lang))
    return card


def cache_freshness(
    words: List[str], cache: CardCache, model: str = DEFAULT_MODEL, lang: str = DEFAULT_LANG,
) -> Tuple[List[str], List[str]]:
    """(missing, outdated): words with no cached card at all, and words whose
    card was not made by the current prompt template + `model`. Order kept."""
    current = (model, prompt_fingerprint(lang))
    fps = cache.fingerprints(words)
    missing, outdated = [], []
    for w in words:
        fp = fps.get(normalize_english(w))
        if fp is None:
            missing.append(w)
        elif fp != current:
            outdated.append(w)
    return missing, outdated


def generate_batch_cached(
    words: List[str],
    cache: CardCache,
    model: str = DEFAULT_MODEL,
    delay: float = 1.0,
    progress_callback=None,
    lang: str = DEFAULT_LANG,
    force: bool = False,
    workers: int = 1,
    refresh: bool = False,
) -> Dict[str, GeneratedCard]:
    """Generate cards for multiple words with caching and batching.

    Which words get (re)generated:
      default       only words with no cached card
      refresh=True  also cards not made by this exact prompt template + model
                    (see prompt_fingerprint). Resumable: re-running after an
                    interruption only does what is still stale.
      force=True    every word, unconditionally

    Returns only cards that are current after the run; a word whose
    regeneration failed keeps its old cached card but is left out of the result.

    workers>1 sends that many API requests concurrently. Only the API calls run
    on worker threads: every cache write and progress line happens on the
    calling thread, because CardCache holds one sqlite3 connection that must not
    be shared across threads. Each card is cached the moment it arrives, so an
    interrupted run keeps everything that already finished.

    Raises FatalAPIError, after saving whatever was in flight, when the API
    refuses requests account-wide (e.g. a spend limit).
    """
    sha = prompt_fingerprint(lang)
    if force:
        cached_data = {}
    else:
        cached_data = cache.get_batch(words)
        if refresh:
            fps = cache.fingerprints(words)
            cached_data = {k: v for k, v in cached_data.items() if fps.get(k) == (model, sha)}
    result = {}

    # Return cached ones
    for w in words:
        norm = normalize_english(w)
        if norm in cached_data:
            result[norm] = _dict_to_card(cached_data[norm])

    uncached = [w for w in words if normalize_english(w) not in result]

    if progress_callback:
        kept = "up to date" if refresh else "cached"
        progress_callback(f"[dim]{len(result)} {kept}, {len(uncached)} to generate[/dim]")

    total = len(uncached) + len(result)
    generated_count = len(result)
    failed: List[str] = []

    def record(w: str, card: Optional[GeneratedCard], error: Optional[Exception]) -> None:
        nonlocal generated_count
        generated_count += 1
        if error is not None:
            failed.append(w)
            if progress_callback:
                progress_callback(
                    f"  [red]{generated_count:4d}/{total}  {w}  — ERROR: {error}[/red]"
                )
            return

        cache.store(w, card._raw_data, model=model, prompt_sha=sha)
        result[normalize_english(w)] = card
        if progress_callback:
            pos = f" ({card.part_of_speech})" if card.part_of_speech else ""
            defn = card.definition_native[:50]
            progress_callback(
                f"  [green]{generated_count:4d}[/green]/{total}  "
                f"[bold]{card.word}[/bold]{pos}  {defn}"
            )

    if workers <= 1:
        for w in uncached:
            try:
                card = generate_card(w, model=model, lang=lang)
            except Exception as e:
                record(w, None, e)
                if _is_fatal(e):
                    raise FatalAPIError(str(e)) from e
            else:
                record(w, card, None)
            if delay > 0:
                time.sleep(delay)
    elif uncached:
        _generate_parallel(uncached, workers, model, lang, delay, record, progress_callback)

    if failed and progress_callback:
        progress_callback(
            f"[red]{len(failed)} failed[/red] (not cached, previous card kept if any): "
            + ", ".join(failed)
        )
    return result


def _generate_parallel(
    words: List[str],
    workers: int,
    model: str,
    lang: str,
    delay: float,
    record,
    progress_callback,
) -> None:
    """Run generate_card over `words` on a thread pool, calling `record` on THIS thread."""
    # One shared client: the SDK's HTTP connection pool is thread-safe. Extra
    # retries absorb the 429s that concurrency makes likelier -- the SDK backs
    # off exponentially and honours retry-after on its own.
    client = _make_client(max_retries=8)

    def work(w: str) -> GeneratedCard:
        card = generate_card(w, model=model, lang=lang, client=client)
        if delay > 0:
            time.sleep(delay)
        return card

    if progress_callback:
        progress_callback(f"[dim]{workers} parallel requests[/dim]")

    # Words are handed to the pool only as slots free up, never queued inside it.
    # So at most `workers` requests exist at any moment, and on Ctrl+C there is
    # no backlog an idle thread could still pick up and start.
    pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="card")
    queue = iter(words)
    running: Dict = {}  # future -> word
    fatal: List[BaseException] = []

    def submit_next() -> None:
        if fatal:  # the account is refusing requests: start nothing new
            return
        w = next(queue, None)
        if w is not None:
            running[pool.submit(work, w)] = w

    def collect(fut) -> None:
        w = running[fut]
        try:
            card = fut.result()
        except Exception as e:
            record(w, None, e)
            if _is_fatal(e) and not fatal:
                fatal.append(e)
                if progress_callback:
                    progress_callback(
                        "[bold red]API refused the request account-wide — starting no new "
                        f"requests, finishing the {len(running) - 1} already sent.[/bold red]"
                    )
        else:
            record(w, card, None)
        # Removed only after recording, so an interrupt mid-record re-drains it
        # (the cache upsert is idempotent) instead of dropping a paid-for card.
        del running[fut]

    def wait_some():
        # Timed wait so Ctrl+C gets through; an untimed wait can swallow it on Windows.
        return wait(set(running), timeout=1.0, return_when=FIRST_COMPLETED).done

    try:
        for _ in range(workers):
            submit_next()
        while running:
            for fut in wait_some():
                collect(fut)
                submit_next()
    except KeyboardInterrupt:
        # Everything still in `running` is already on the wire and billed either
        # way: wait for it and cache what comes back before stopping.
        if running and progress_callback:
            progress_callback(
                f"[yellow]Interrupted — saving {len(running)} request(s) already "
                f"sent before stopping. Ctrl+C again to skip saving them.[/yellow]"
            )
        while running:
            for fut in wait_some():
                collect(fut)
        raise
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    if fatal:
        raise FatalAPIError(str(fatal[0])) from fatal[0]
