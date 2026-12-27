"""Click CLI for English C1+ Anki deck generator."""
import os
import sys

if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import click
from anki_common.console import get_console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from anki_common.tts import DEFAULT_EN_VOICE
from .card_cache import CardCache
from .config import DEFAULT_AUDIO_DIR, DEFAULT_CARD_CACHE, DEFAULT_LANG, DEFAULT_MODEL, DEFAULT_WORD_DB
from .deck_builder import build_apkg
from .generator import (
    FatalAPIError,
    GeneratedCard,
    cache_freshness,
    delete_api_key,
    generate_batch_cached,
    generate_card,
    generate_card_cached,
    get_api_key,
    store_api_key,
)
from .normalizer import normalize_english
from .word_db import IN_ANKI, SKIPPED, WordDB
from .wordlists import get_all_lists, get_stats

console = get_console()


def _display_card(card: GeneratedCard):
    """Display a generated card in the terminal."""
    pronunciation = f"  {card.pronunciation}" if card.pronunciation else ""
    console.print(Panel(
        f"[bold]{card.word}[/bold]  [dim]({card.part_of_speech})[/dim]  "
        f"[italic]{card.register}[/italic]{pronunciation}\n\n"
        f"[green]{card.definition_native}[/green]\n"
        f"[dim]{card.definition_en}[/dim]\n"
        + (f"[dim italic]{card.morphology}[/dim italic]\n" if card.morphology else ""),
        title="Definition", width=75,
    ))

    if card.examples:
        ex_text = ""
        for ex in card.examples:
            reg = f" [{ex.get('register', '')}]" if ex.get('register') else ""
            level = ex.get("level", "")
            if level:
                ex_text += f"  [magenta]{level}[/magenta]\n"
            ex_text += f"  [blue]{ex.get('en', '')}[/blue][dim]{reg}[/dim]\n"
            translation = next(
                (ex[k] for k in ("th", "ru", "native") if ex.get(k)), ""
            )
            if translation:
                ex_text += f"  [green]{translation}[/green]\n"
        console.print(Panel(ex_text.rstrip(), title="Examples", width=75))

    if card.collocations:
        console.print(f"  [bold]Collocations:[/bold] {', '.join(card.collocations)}")

    if card.synonyms:
        for s in card.synonyms:
            console.print(
                f"  [bold]{s.get('word', '')}[/bold] — "
                f"[dim]{s.get('distinction', '')}[/dim]"
            )

    if card.usage_note:
        console.print(f"  [yellow]Note:[/yellow] {card.usage_note}")
    if card.native_trap:
        console.print(f"  [red]Warning:[/red] {card.native_trap}")
    if card.cultural_note:
        console.print(f"  [blue]Culture:[/blue] {card.cultural_note}")


def _interactive_review(card: GeneratedCard, word: str) -> str:
    """Show card and prompt for action. Returns 'accept', 'regenerate', or 'skip'."""
    _display_card(card)
    console.print()
    action = Prompt.ask(
        "[bold]Action[/bold]",
        choices=["a", "r", "s"],
        default="a",
    )
    return {"a": "accept", "r": "regenerate", "s": "skip"}[action]


# ── Commands ──────────────────────────────────────────────────────

@click.group()
def cli():
    """English C1+ vocabulary deck generator for Russian speakers."""
    pass


@cli.command("import-lists")
@click.option("--category", "-c",
              type=click.Choice(["all"] + list(get_all_lists().keys())),
              default="all",
              help="Which built-in category list to import (default: all)")
@click.option("--db", type=click.Path(), default=DEFAULT_WORD_DB,
              help="Word database path")
def import_lists(category, db):
    """Import built-in word lists into the database."""
    all_lists = get_all_lists()
    categories = list(all_lists.keys()) if category == "all" else [category]

    with WordDB(db) as wdb:
        for cat in categories:
            words = all_lists[cat]
            stats = wdb.import_list(words, cat)
            console.print(
                f"  [bold]{cat}[/bold]: {stats['imported']} imported, "
                f"{stats['skipped']} already existed"
            )

        if category == "all":
            valid = [w for lst in all_lists.values() for w, _ in lst]
            pruned = wdb.prune_builtins(valid)
            if pruned:
                console.print(f"  [yellow]Pruned {pruned} removed built-in entries[/yellow]")

        total = wdb.stats()
        console.print(f"\n[green]Total words in DB: {total['total']}[/green]")


@cli.command("status")
@click.option("--category", "-c", default=None,
              help="Filter by category (awl, phrasal, idiom, user)")
@click.option("--db", type=click.Path(), default=DEFAULT_WORD_DB,
              help="Word database path")
@click.option("--cache-db", type=click.Path(), default=DEFAULT_CARD_CACHE,
              help="Card cache path")
def status(category, db, cache_db):
    """Show word database and cache statistics."""
    with WordDB(db) as wdb:
        stats = wdb.stats(category)

        table = Table(title="English C1+ Word Database")
        table.add_column("Metric", style="bold")
        table.add_column("Value", justify="right")

        table.add_row("Total words", str(stats["total"]))
        table.add_row("Pending", f"[yellow]{stats['pending']}[/yellow]")
        table.add_row("In Anki", f"[green]{stats['in_anki']}[/green]")
        table.add_row("Skipped", f"[dim]{stats['skipped']}[/dim]")

        if stats.get("categories"):
            table.add_section()
            for cat, cnt in stats["categories"].items():
                table.add_row(f"  {cat}", str(cnt))

        console.print(table)

    with CardCache(cache_db) as cache:
        cs = cache.stats()
        console.print(f"\nCard cache: [green]{cs['total']}[/green] cards generated")


@cli.command("pending")
@click.option("--category", "-c", default=None,
              help="Filter by category")
@click.option("-n", "--count", type=int, default=20,
              help="Number of words to show")
@click.option("--db", type=click.Path(), default=DEFAULT_WORD_DB,
              help="Word database path")
def pending(category, count, db):
    """List unprocessed words."""
    with WordDB(db) as wdb:
        words = wdb.get_pending(category=category, limit=count)

    if not words:
        console.print("[green]No pending words![/green]")
        return

    table = Table(title=f"Pending Words ({len(words)} shown)")
    table.add_column("#", style="dim", justify="right")
    table.add_column("Word", style="bold")
    table.add_column("Category", style="cyan")
    table.add_column("Hint", style="dim")

    for i, w in enumerate(words, 1):
        table.add_row(str(i), w["original"], w["category"], w.get("hint", "") or "")

    console.print(table)


@cli.command("preview")
@click.argument("word")
@click.option("--model", "-m", default=DEFAULT_MODEL,
              help="Claude model to use")
@click.option("--lang", default=DEFAULT_LANG,
              help="Native language for definitions (ru, th, etc.)")
def preview(word, model, lang):
    """Preview a card for a word (dry run, no caching).

    Uses a language-specific prompt template from prompts/english/card_prompt_{lang}.txt
    """
    console.print(f"[bold]Generating preview for:[/bold] {word} [dim](lang={lang})[/dim]")
    try:
        card = generate_card(word, model=model, lang=lang)
    except FileNotFoundError as e:
        console.print(f"[red]{e}[/red]")
        return
    _display_card(card)


@cli.command("add")
@click.argument("words", nargs=-1, required=True)
@click.option("--model", "-m", default=DEFAULT_MODEL,
              help="Claude model to use")
@click.option("--lang", default=DEFAULT_LANG,
              help="Native language for definitions (ru, th, etc.)")
@click.option("--db", type=click.Path(), default=DEFAULT_WORD_DB,
              help="Word database path")
@click.option("--cache-db", type=click.Path(), default=DEFAULT_CARD_CACHE,
              help="Card cache path")
@click.option("--no-review", is_flag=True,
              help="Auto-accept all cards without review")
@click.option("--with-audio", is_flag=True,
              help="Synthesize native English TTS audio via edge-tts")
@click.option("--audio-dir", type=click.Path(), default=DEFAULT_AUDIO_DIR,
              help="Audio cache directory")
@click.option("--tts-voice", default=DEFAULT_EN_VOICE, show_default=True,
              help="Edge TTS voice for English pronunciation")
@click.option("-o", "--output", type=click.Path(), default=None,
              help="Output APKG path (auto-generated if omitted)")
def add(words, model, lang, db, cache_db, no_review, with_audio, audio_dir, tts_voice, output):
    """Add hand-picked words: generate cards, review, write APKG.

    Examples:
      python -m english_anki add ubiquitous eloquent albeit
      python -m english_anki add "break down" --lang th --no-review
    """
    accepted = []

    with WordDB(db) as wdb, CardCache(cache_db) as cache:
        for word in words:
            console.print(f"\n[bold]--- {word} ---[/bold]")

            # Add to DB if not there
            wdb.add_user_word(word)

            # Generate with retry loop
            force = False
            max_attempts = 3
            for attempt in range(max_attempts):
                try:
                    card = generate_card_cached(word, cache, model=model, force=force, lang=lang)
                except FileNotFoundError as e:
                    console.print(f"[red]{e}[/red]")
                    return

                if no_review:
                    action = "accept"
                else:
                    action = _interactive_review(card, word)

                if action == "accept":
                    accepted.append(card)
                    wdb.mark_processed(word, IN_ANKI)
                    console.print(f"  [green]Accepted: {word}[/green]")
                    break
                elif action == "regenerate":
                    force = True
                    console.print("  [yellow]Regenerating...[/yellow]")
                elif action == "skip":
                    wdb.mark_processed(word, SKIPPED, "skipped during add")
                    console.print(f"  [dim]Skipped: {word}[/dim]")
                    break

    if not accepted:
        console.print("\n[yellow]No cards accepted.[/yellow]")
        return

    # Build APKG
    cards_dict = {normalize_english(c.word): c for c in accepted}
    tags = ["auto-generated", "source::add"]
    result_path = build_apkg(
        cards_dict, output_path=output, tags=tags, lang=lang,
        with_audio=with_audio, audio_dir=audio_dir, tts_voice=tts_voice,
        progress_callback=lambda msg: console.print(f"  {msg}"),
    )
    console.print(
        f"\n[bold green]APKG created:[/bold green] {result_path}\n"
        f"  {len(accepted)} words ({len(accepted) * 2} cards: recognition + recall)"
    )


@cli.command("generate")
@click.option("--category", "-c", default=None,
              help="Generate for a specific category (awl, phrasal, idiom, user)")
@click.option("-n", "--count", type=int, default=None,
              help="Max words to generate (default: all pending)")
@click.option("--model", "-m", default=DEFAULT_MODEL,
              help="Claude model to use")
@click.option("--lang", default=DEFAULT_LANG,
              help="Native language for definitions (ru, th, etc.)")
@click.option("--db", type=click.Path(), default=DEFAULT_WORD_DB,
              help="Word database path")
@click.option("--cache-db", type=click.Path(), default=DEFAULT_CARD_CACHE,
              help="Card cache path")
@click.option("-y", "--yes", is_flag=True,
              help="Skip confirmation prompt")
@click.option("--delay", type=float, default=1.0,
              help="Delay between API batches in seconds")
@click.option("--refresh", is_flag=True,
              help="Regenerate cards that are missing or were made by a different prompt "
                   "template or model. Resumable: re-running only does what is left.")
@click.option("--force", is_flag=True,
              help="Regenerate EVERY word unconditionally, even cards that are already current.")
@click.option("--workers", "-j", type=click.IntRange(1, 32), default=1, show_default=True,
              help="Parallel API requests. Faster, but can hit your account's rate "
                   "limits; 429s are retried automatically with backoff.")
def generate_cmd(category, count, model, lang, db, cache_db, yes, delay, refresh, force, workers):
    """Generate cards for pending words from the database.

    Uses the word DB to find unprocessed words, generates cards via Claude API,
    and caches results. Does NOT build an APKG — use build-deck for that.

    Examples:
      python -m english_anki generate --category awl -n 50 -y
      python -m english_anki generate -c phrasal --lang th -y
      python -m english_anki generate  # all pending words
      python -m english_anki generate -c awl --refresh -y  # after a prompt change; resumable
      python -m english_anki generate -c awl --refresh -y -j 4  # 4 requests at a time
    """
    with WordDB(db) as wdb:
        if refresh or force:
            # These redo words that already have cards, so pending status
            # (which only `add` ever sets) is the wrong filter here.
            todo = wdb.get_by_category(category) if category else wdb.get_all()
        else:
            todo = wdb.get_pending(category=category, limit=count)
    word_strs = [w["original"] for w in todo]

    if force:
        header = f"Regenerating ALL {len(word_strs)} cards  [yellow](overwrites cached cards)[/yellow]"
    elif refresh:
        with CardCache(cache_db) as cache:
            missing, outdated = cache_freshness(word_strs, cache, model, lang)
        todo_set = set(missing) | set(outdated)
        current = len(word_strs) - len(todo_set)
        word_strs = [w for w in word_strs if w in todo_set]
        header = (f"Regenerating {len(word_strs)} cards: {len(missing)} missing + "
                  f"{len(outdated)} outdated  [dim]({current} already up to date, skipped)[/dim]")
    else:
        header = f"Generating cards for {len(word_strs)} words"
    if (refresh or force) and count:
        word_strs = word_strs[:count]

    if not word_strs:
        console.print("[green]Nothing to generate — every card is up to date.[/green]")
        return

    console.print(f"[bold]{header}[/bold]" + (f" (category: {category})" if category else ""))

    if not yes and not click.confirm("Proceed?"):
        return

    with CardCache(cache_db) as cache:
        def progress(msg):
            console.print(f"  {msg}")

        try:
            result = generate_batch_cached(
                word_strs, cache, model=model, delay=delay,
                progress_callback=progress, lang=lang, force=force, refresh=refresh,
                workers=workers,
            )
        except FileNotFoundError as e:
            console.print(f"[red]{e}[/red]")
            return
        except FatalAPIError as e:
            _report_fatal(e)
            raise SystemExit(1)

        console.print(f"\n[bold green]Done![/bold green] {len(result)} cards cached.")


def _report_fatal(error: FatalAPIError) -> None:
    console.print(
        "\n[bold red]Stopped — the API is refusing requests for this account:[/bold red]\n"
        f"  {error}\n"
        "Every card finished before this point is saved. Fix the account (limit, credit, key),\n"
        "then re-run with [bold]--refresh[/bold] (not --force): cards already done are skipped."
    )


def _warn_if_incomplete(missing, outdated, lang, cache_db, model) -> None:
    """Loud end-of-build notice: the last thing printed, so it cannot scroll away."""
    if not missing and not outdated:
        return

    def sample(ws):
        return ", ".join(ws[:8]) + (f"  (+{len(ws) - 8} more)" if len(ws) > 8 else "")

    lines = ["[bold yellow]WARNING — this deck is not fully up to date[/bold yellow]"]
    if missing:
        lines.append(
            f"  [bold]{len(missing)}[/bold] words have NO card and are NOT in this .apkg "
            f"(importing it leaves those notes in Anki unchanged):\n    {sample(missing)}"
        )
    if outdated:
        lines.append(
            f"  [bold]{len(outdated)}[/bold] cards were made by an older prompt or model "
            f"and are included as they are:\n    {sample(outdated)}"
        )
    model_arg = f" --model {model}" if model != DEFAULT_MODEL else ""
    lines.append(
        "  Fix (only regenerates these, skips the rest):\n"
        f"    python -m english_anki generate --refresh --lang {lang} "
        f"--cache-db {cache_db}{model_arg} -j 16 --delay 0"
    )
    console.print("\n" + "\n".join(lines))


@cli.command("skip")
@click.argument("words", nargs=-1, required=True)
@click.option("--reason", "-r", default=None,
              help="Reason for skipping")
@click.option("--db", type=click.Path(), default=DEFAULT_WORD_DB,
              help="Word database path")
def skip(words, reason, db):
    """Mark words as skipped in the database.

    Examples:
      python -m english_anki skip area data --reason "already know"
    """
    with WordDB(db) as wdb:
        for word in words:
            if wdb.mark_processed(word, SKIPPED, reason):
                console.print(f"  [dim]Skipped: {word}[/dim]")
            else:
                console.print(f"  [yellow]Not found: {word}[/yellow]")


@cli.command("build-deck")
@click.option("--category", "-c", default=None,
              help="Build from specific category only")
@click.option("--deck-name", default=None,
              help="Custom deck name")
@click.option("-o", "--output", type=click.Path(), default=None,
              help="Output APKG path")
@click.option("--lang", default=DEFAULT_LANG,
              help="Native language for definitions (ru, th, etc.)")
@click.option("--db", type=click.Path(), default=DEFAULT_WORD_DB,
              help="Word database path")
@click.option("--cache-db", type=click.Path(), default=DEFAULT_CARD_CACHE,
              help="Card cache path")
@click.option("--with-audio", is_flag=True,
              help="Synthesize native English TTS audio via edge-tts")
@click.option("--audio-dir", type=click.Path(), default=DEFAULT_AUDIO_DIR,
              help="Audio cache directory")
@click.option("--tts-voice", default=DEFAULT_EN_VOICE, show_default=True,
              help="Edge TTS voice for English pronunciation")
@click.option("--generate-missing", is_flag=True,
              help="Generate cards for uncached words before building")
@click.option("--model", "-m", default=DEFAULT_MODEL,
              help="Claude model (if --generate-missing)")
@click.option("-y", "--yes", is_flag=True,
              help="Skip confirmation")
@click.option("--refresh", is_flag=True,
              help="Before building, regenerate cards that are missing or were made by a "
                   "different prompt template or model. Resumable.")
@click.option("--force", is_flag=True,
              help="Before building, regenerate EVERY card unconditionally.")
@click.option("--workers", "-j", type=click.IntRange(1, 32), default=1, show_default=True,
              help="Parallel API requests. Faster, but can hit your account's rate "
                   "limits; 429s are retried automatically with backoff.")
def build_deck_cmd(category, deck_name, output, lang, db, cache_db, with_audio,
                   audio_dir, tts_voice, generate_missing, model, yes, refresh,
                   force, workers):
    """Build an APKG deck from cached cards.

    Assembles all cached words (or a specific category) into an Anki deck.
    Each word produces two cards: Recognition (EN→RU) and Recall (RU→EN).

    Examples:
      python -m english_anki build-deck -o english_c1.apkg
      python -m english_anki build-deck -c awl --deck-name "Academic English" -o awl.apkg
      python -m english_anki build-deck -c phrasal --generate-missing -y -o phrasal.apkg
      python -m english_anki build-deck --refresh -y -o english_c1.apkg
    """
    with WordDB(db) as wdb:
        if category:
            words = wdb.get_by_category(category)
        else:
            words = wdb.get_all()

    if not words:
        console.print("[red]No words in database. Run import-lists first.[/red]")
        return

    word_strs = [w["original"] for w in words]

    if deck_name is None:
        if category:
            deck_name = f"English C1+ — {category.upper()}"
        else:
            deck_name = "English C1+"

    console.print(
        f"[bold]Building deck:[/bold] {deck_name}\n"
        f"  Words: {len(word_strs)}"
        + (f" (category: {category})" if category else "")
    )

    with CardCache(cache_db) as cache:
        from .generator import _dict_to_card

        def progress(msg):
            console.print(f"    {msg}")

        missing, outdated = cache_freshness(word_strs, cache, model, lang)
        if force:
            to_do = len(word_strs)
            what = f"--force: regenerating all {to_do} cards (overwrites the cache)"
        elif refresh:
            to_do = len(missing) + len(outdated)
            what = f"--refresh: regenerating {len(missing)} missing + {len(outdated)} outdated"
        elif generate_missing:
            to_do = len(missing)
            what = f"{to_do} words not cached — generating..."
        else:
            to_do = 0

        if to_do:
            console.print(f"  [yellow]{what}[/yellow]")
            if not yes and not click.confirm("Generate cards now?"):
                return
            try:
                generate_batch_cached(
                    word_strs, cache, model=model, progress_callback=progress,
                    lang=lang, force=force, refresh=refresh, workers=workers,
                )
            except FileNotFoundError as e:
                console.print(f"[red]{e}[/red]")
                return
            except FatalAPIError as e:
                _report_fatal(e)
                raise SystemExit(1)
            missing, outdated = cache_freshness(word_strs, cache, model, lang)

        # Build from everything cached, not just what this run produced: a word
        # whose regeneration failed keeps its previous card instead of vanishing.
        cached_data = cache.get_batch(word_strs)
        cards_dict = {k: _dict_to_card(v) for k, v in cached_data.items()}

    tags = ["auto-generated"]
    if category:
        tags.append(f"category::{category}")

    def build_progress(msg):
        console.print(f"  {msg}")

    result_path = build_apkg(
        cards_dict, deck_name=deck_name, output_path=output, tags=tags, lang=lang,
        with_audio=with_audio, audio_dir=audio_dir, tts_voice=tts_voice,
        progress_callback=build_progress,
    )
    console.print(
        f"\n[bold green]Deck created:[/bold green] {result_path}\n"
        f"  {len(cards_dict)} words ({len(cards_dict) * 2} cards: recognition + recall)"
    )
    _warn_if_incomplete(missing, outdated, lang, cache_db, model)


@cli.command("cache-status")
@click.option("--cache-db", type=click.Path(), default=DEFAULT_CARD_CACHE,
              help="Card cache path")
def cache_status(cache_db):
    """Show card cache statistics."""
    with CardCache(cache_db) as cache:
        stats = cache.stats()
        console.print(
            f"Card cache: [green]{stats['total']}[/green] words cached"
        )
        if stats.get("models"):
            for m, cnt in stats["models"].items():
                console.print(f"  {m}: {cnt}")


@cli.command("set-key")
def set_key():
    """Store Anthropic API key in OS credential store."""
    existing = get_api_key()
    if existing:
        console.print("[yellow]Key already stored.[/yellow]")
        if not click.confirm("Overwrite?"):
            return
    key = click.prompt("Anthropic API key", hide_input=True)
    if key.strip():
        store_api_key(key.strip())
        console.print("[green]Stored.[/green]")


@cli.command("clear-key")
def clear_key():
    """Remove stored Anthropic API key."""
    delete_api_key()
    console.print("[green]Removed.[/green]")


if __name__ == "__main__":
    cli()
