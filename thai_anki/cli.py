"""Click CLI for `thai_anki` — Thai from Scratch for Russian Native Speakers.

Supports three interchangeable LLM backends via `--provider` (or `THAI_ANKI_PROVIDER`):
- `anthropic`: Anthropic API (`claude-opus-5-5` default, `set-key`)
- `agy`: Headless Google Antigravity CLI (`agy -p`, uses your Google One Pro/Ultra sign-in!)
- `gemini`: Google Gemini Developer API (`gemini-pro-latest` default, `set-gemini-key`)
"""
from __future__ import annotations

import sys
import urllib.request
from typing import List, Optional, Tuple

import click
from rich.panel import Panel
from rich.table import Table

from anki_common.auth import (
    delete_api_key,
    delete_gemini_key,
    store_api_key,
    store_gemini_key,
)
from anki_common.console import get_console
from anki_common.llm_providers import (
    PROVIDER_DEFAULT_BATCH_SIZE,
    PROVIDER_DEFAULT_MODELS,
    PROVIDERS,
    check_provider_ready,
    resolve_provider_model,
)
from anki_common.tts import DEFAULT_TH_MALE_VOICE

from .card_cache import ThaiCardCache
from .config import (
    DEFAULT_AUDIO_DIR,
    DEFAULT_CARD_CACHE,
    DEFAULT_DECK_NAME,
    DEFAULT_IMAGE_DIR,
    DEFAULT_WORD_DB,
    FONTS_DIR,
    STAGES,
)
from .deck_builder import build_apkg, build_interleaved_curriculum
from .freq_db import ThaiWordDB, WordRecord
from .generator import (
    FatalAPIError,
    generate_single_vocab_card,
    prompt_fingerprint,
    run_script_generation,
    run_vocab_generation,
)
from .grammar_presets import get_grammar_cards
from .phonetics import analyze_thai
from .script_data import get_script_items

console = get_console()

_PROVIDER_CHOICE = click.Choice(list(PROVIDERS), case_sensitive=False)

_FONT_CANDIDATE_URLS = {
    "_Sarabun-Regular.ttf": [
        "https://raw.githubusercontent.com/google/fonts/main/ofl/sarabun/Sarabun-Regular.ttf",
        "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/sarabun/Sarabun-Regular.ttf",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/notosansthailooped/NotoSansThaiLooped%5Bwdth%2Cwght%5D.ttf",
    ],
    "_Kanit-Regular.ttf": [
        "https://raw.githubusercontent.com/google/fonts/main/ofl/kanit/Kanit-Regular.ttf",
        "https://cdn.jsdelivr.net/gh/google/fonts@main/ofl/kanit/Kanit-Regular.ttf",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/prompt/Prompt-Regular.ttf",
    ],
}


def _resolve_stages(stages_opt: Tuple[int, ...], level_opt: Optional[str]) -> Optional[List[int]]:
    """Resolve CLI `--stage` and `--level` flags into an ordered stage list."""
    if stages_opt:
        return sorted(set(stages_opt))
    if not level_opt or level_opt.lower() == "all":
        return None
    lv = level_opt.lower()
    if lv == "a1":
        return [0, 1, 2, 3, 4, 5, 6]
    if lv == "a2":
        return [0, 1, 2, 3, 4, 5, 6, 7]
    if lv == "a2-only":
        return [7]
    if lv == "script":
        return [0, 1, 2, 3, 4, 5]
    return None


@click.group()
def cli():
    """Thai from Scratch Anki deck generator (RU native → TH relocation & family)."""


@cli.command("set-key")
@click.option("--key", prompt="Anthropic API key", hide_input=True)
def set_key_cmd(key: str):
    """Store Anthropic API key in OS Credential Manager (shared across suite)."""
    store_api_key(key.strip())
    console.print("[green]Anthropic API key saved to OS credential store.[/green]")


@cli.command("clear-key")
def clear_key_cmd():
    """Remove stored Anthropic API key."""
    delete_api_key()
    console.print("[yellow]Removed stored Anthropic API key.[/yellow]")


@cli.command("set-gemini-key")
@click.option("--key", prompt="Google AI Studio Gemini API key", hide_input=True)
def set_gemini_key_cmd(key: str):
    """Store Gemini API key in OS Credential Manager (`--provider gemini`)."""
    store_gemini_key(key.strip())
    console.print("[green]Gemini API key saved to OS credential store.[/green]")


@cli.command("clear-gemini-key")
def clear_gemini_key_cmd():
    """Remove stored Gemini API key."""
    delete_gemini_key()
    console.print("[yellow]Removed stored Gemini API key.[/yellow]")


@cli.command("providers")
def providers_cmd():
    """Inspect readiness, default models, and batch sizes of all 3 LLM providers."""
    table = Table(title="Thai Anki — LLM Providers (`--provider` / `THAI_ANKI_PROVIDER`)")
    table.add_column("Provider", style="bold cyan")
    table.add_column("Ready", justify="center")
    table.add_column("Default Model")
    table.add_column("Batch Size", justify="right")
    table.add_column("Billing / Auth Details")

    for prov in PROVIDERS:
        ok, detail = check_provider_ready(prov)
        badge = "[green]YES[/green]" if ok else "[yellow]NO[/yellow]"
        table.add_row(
            prov,
            badge,
            PROVIDER_DEFAULT_MODELS[prov],
            str(PROVIDER_DEFAULT_BATCH_SIZE[prov]),
            detail,
        )
    console.print(table)


@cli.command("init-db")
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True, help="SQLite lexicon path.")
@click.option("--import-corpus", "do_corpus", is_flag=True, help="Also expand DB from wordfreq + pythainlp.")
@click.option("--max-words", default=2500, show_default=True, type=int, help="Max ranked words when importing corpus.")
def init_db_cmd(db: str, do_corpus: bool, max_words: int):
    """Seed `thai_words.sq3` with built-in A1/A2 vocabulary & Thailand relocation phrases."""
    with ThaiWordDB(db) as wdb:
        res = wdb.seed_builtin()
        console.print(
            f"[green]Seeded {db}:[/green] {res['vocab_upserted']} built-in words, "
            f"{res['phrases_upserted']} relocation/family phrases (total rows: {wdb.count()})."
        )
        if do_corpus:
            c_res = wdb.import_corpus(max_words=max_words)
            console.print(
                f"[green]Corpus expansion:[/green] +{c_res['added']} words added "
                f"(skipped {c_res['skipped_fragments']} non-dictionary fragments; max rank {c_res['total_rank']})."
            )


@cli.command("import-csv")
@click.argument("csv_path", type=click.Path(exists=True))
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
def import_csv_cmd(csv_path: str, db: str):
    """Import additional ranked Thai vocabulary from a CSV file."""
    with ThaiWordDB(db) as wdb:
        wdb.ensure_seeded()
        res = wdb.import_csv(csv_path)
        console.print(
            f"[green]Imported {res['added']} new words[/green] "
            f"({res['duplicates_skipped']} duplicates skipped)."
        )


@cli.command("download-fonts")
def download_fonts_cmd():
    """Download OFL looped (`_Sarabun`) & loopless (`_Kanit`) Thai TTF fonts for APKG embedding."""
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    valid_magic = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf")

    for fname, urls in _FONT_CANDIDATE_URLS.items():
        dest = FONTS_DIR / fname
        console.print(f"Downloading {fname}...")
        saved = False
        last_err = None
        for url in urls:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "thai-anki/0.1"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                if len(data) < 4096 or not data[:4] in valid_magic:
                    raise ValueError(f"Invalid TTF header from {url}")
                dest.write_bytes(data)
                console.print(f"  [green]Saved {dest} ({len(data) // 1024} KB)[/green]")
                saved = True
                break
            except Exception as exc:
                last_err = exc
        if not saved:
            console.print(
                f"  [yellow]Could not download {fname} ({last_err}). "
                f"OS fallback Thai fonts (Tahoma / Leelawadee UI / Thonburi / Sukhumvit Set) will still work.[/yellow]"
            )


@cli.command("curriculum")
@click.option("--stage", "-s", multiple=True, type=click.IntRange(0, 7), help="Filter by stage(s) 0..7.")
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
def curriculum_cmd(stage: Tuple[int, ...], db: str):
    """Display the 8-stage adult spiral curriculum breakdown and note/card counts."""
    stages = list(stage) if stage else list(STAGES.keys())
    with ThaiWordDB(db) as wdb:
        wdb.ensure_seeded()
        table = Table(title="Thai from Scratch (RU) — 8-Stage Relocation Curriculum")
        table.add_column("Stage", style="bold cyan", justify="right")
        table.add_column("CEFR", style="magenta")
        table.add_column("Script/Ear", justify="right")
        table.add_column("Grammar", justify="right")
        table.add_column("Phrases", justify="right")
        table.add_column("Vocab", justify="right")
        table.add_column("Notes", style="bold", justify="right")
        table.add_column("Focus")

        tot_s = tot_g = tot_p = tot_v = 0
        for st in stages:
            info = STAGES[st]
            n_scr = len(get_script_items([st]))
            n_grm = len(get_grammar_cards([st]))
            n_phr = len(wdb.query_entries(stages=[st], entry_kind="phrase"))
            n_voc = len(wdb.query_entries(stages=[st], entry_kind="vocab"))
            tot = n_scr + n_grm + n_phr + n_voc
            tot_s += n_scr
            tot_g += n_grm
            tot_p += n_phr
            tot_v += n_voc
            table.add_row(
                f"S{st}",
                info["cefr"],
                str(n_scr),
                str(n_grm),
                str(n_phr),
                str(n_voc),
                str(tot),
                info["focus"],
            )

        table.add_section()
        table.add_row(
            "TOTAL",
            "A0→A2",
            str(tot_s),
            str(tot_g),
            str(tot_p),
            str(tot_v),
            str(tot_s + tot_g + tot_p + tot_v),
            "Interleaved via monotonic Anki due positions",
        )
        console.print(table)


@cli.command("status")
@click.option("--provider", "-p", type=_PROVIDER_CHOICE, envvar="THAI_ANKI_PROVIDER", default="anthropic", show_default=True)
@click.option("--model", default=None, help="Target model (defaults to provider's default model).")
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
@click.option("--cache-db", default=DEFAULT_CARD_CACHE, show_default=True)
def status_cmd(provider: str, model: Optional[str], db: str, cache_db: str):
    """Show stage coverage and cache freshness against current provider, model, and prompt SHA."""
    _, _, cache_model = resolve_provider_model(provider, model)
    v_sha = prompt_fingerprint("vocab")
    s_sha = prompt_fingerprint("script")

    with ThaiWordDB(db) as wdb, ThaiCardCache(cache_db) as cache:
        wdb.ensure_seeded()
        table = Table(
            title=f"Thai Deck Status (provider={provider}, cache_model={cache_model}, vocab_sha={v_sha[:8]})"
        )
        table.add_column("Stage", style="cyan")
        table.add_column("Vocab+Phrases", justify="right")
        table.add_column("Current", style="green", justify="right")
        table.add_column("Outdated", style="yellow", justify="right")
        table.add_column("Missing", style="red", justify="right")
        table.add_column("Script Enrichable", justify="right")
        table.add_column("Script Cached", style="green", justify="right")

        for st in STAGES:
            recs = wdb.query_entries(stages=[st])
            keys = [r.key for r in recs]
            missing, outdated = cache.freshness(keys, cache_model, v_sha)
            current = len(keys) - len(missing) - len(outdated)

            scr_items = [
                it for it in get_script_items([st]) if it.item_type in ("consonant", "vowel")
            ]
            s_keys = [it.key for it in scr_items]
            s_miss, s_out = cache.freshness(s_keys, cache_model, s_sha)
            s_cur = len(s_keys) - len(s_miss) - len(s_out)

            table.add_row(
                f"S{st} ({STAGES[st]['cefr']})",
                str(len(keys)),
                str(current),
                str(len(outdated)),
                str(len(missing)),
                str(len(s_keys)),
                f"{s_cur}/{len(s_keys)}",
            )

        console.print(table)


@cli.command("cache-status")
@click.option("--cache-db", default=DEFAULT_CARD_CACHE, show_default=True)
def cache_status_cmd(cache_db: str):
    """Display raw SQLite card cache statistics."""
    with ThaiCardCache(cache_db) as cache:
        st = cache.stats()
        console.print(f"[bold]Cache file:[/bold] {cache_db} — total cached items: [green]{st['total']}[/green]")
        if st["by_kind"]:
            console.print("  By kind:  " + ", ".join(f"{k}={v}" for k, v in st["by_kind"].items()))
        if st["models"]:
            console.print("  By model: " + ", ".join(f"{k}={v}" for k, v in st["models"].items()))


@cli.command("preview")
@click.argument("thai_items", nargs=-1)
@click.option("--stage", "-s", type=click.IntRange(0, 7), help="Preview sample items from stage.")
@click.option("--count", "-n", default=3, show_default=True, type=int)
@click.option("--live", is_flag=True, help="Query LLM live (dry-run, does not write cache).")
@click.option("--provider", "-p", type=_PROVIDER_CHOICE, envvar="THAI_ANKI_PROVIDER", default="anthropic", show_default=True)
@click.option("--model", default=None, help="Override model for `--live` preview.")
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
@click.option("--cache-db", default=DEFAULT_CARD_CACHE, show_default=True)
def preview_cmd(
    thai_items: Tuple[str, ...],
    stage: Optional[int],
    count: int,
    live: bool,
    provider: str,
    model: Optional[str],
    db: str,
    cache_db: str,
):
    """Inspect deterministic phonetics/ร-rules and cached (or `--live` LLM) card data."""
    with ThaiWordDB(db) as wdb, ThaiCardCache(cache_db) as cache:
        wdb.ensure_seeded()
        targets: List[WordRecord] = []
        if thai_items:
            for t in thai_items:
                matches = [r for r in wdb.query_entries() if r.thai == t.strip()]
                if matches:
                    targets.append(matches[0])
                else:
                    targets.append(
                        WordRecord(
                            key=f"vocab:{t.strip()}",
                            thai=t.strip(),
                            entry_kind="vocab",
                            russian_seed="",
                            pos="",
                            category="preview",
                            level="A1",
                            stage=6,
                            min_script_stage=analyze_thai(t.strip()).min_script_stage,
                            freq_rank=0,
                            zipf_score=0.0,
                            speaker="male",
                            recall_flag=1,
                            notes_seed="",
                            tts_override="",
                            source="preview",
                            status=0,
                        )
                    )
        else:
            st = stage if stage is not None else 4
            targets = wdb.query_entries(stages=[st])[:count]

        for rec in targets:
            analysis = analyze_thai(rec.thai)
            cached = (
                generate_single_vocab_card(rec, model=model, provider=provider)
                if live
                else cache.get(rec.key)
            )
            lines = [
                f"[bold cyan]{rec.thai}[/bold cyan]  ({rec.entry_kind}, {rec.level}, Stage {rec.stage}, min_script=S{analysis.min_script_stage})",
                f"[bold]Seed RU:[/bold] {rec.russian_seed or '(none)'}",
            ]
            if analysis.g2p_ipa:
                lines.append(f"[bold]G2P IPA:[/bold] {analysis.g2p_ipa}")
            if analysis.r_rules:
                lines.append(
                    "[bold yellow]ร-rules:[/bold yellow] "
                    + "; ".join(f"{r.badge_ru} — {r.detail_ru}" for r in analysis.r_rules)
                )
            if cached:
                lines.append(f"[bold green]Generated RU:[/bold green] {cached.get('russian')}")
                if cached.get("components_ru"):
                    lines.append(f"[bold]Components:[/bold] {cached['components_ru']}")
                if cached.get("russian_trap"):
                    lines.append(f"[bold]Trap:[/bold] {cached['russian_trap']}")
                for ex in cached.get("examples") or []:
                    lines.append(f"  • [{ex.get('speaker', 'male')}] {ex.get('th')} — {ex.get('ru')}")
            else:
                lines.append(f"[dim](Not yet in LLM cache; pass --live -p {provider} to dry-run generation)[/dim]")
            console.print(Panel("\n".join(lines), expand=False))


@cli.command("skip")
@click.argument("thai_items", nargs=-1, required=True)
@click.option("--reason", default="", help="Optional skip reason.")
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
def skip_cmd(thai_items: Tuple[str, ...], reason: str, db: str):
    """Mark specific words or phrases as skipped."""
    with ThaiWordDB(db) as wdb:
        wdb.ensure_seeded()
        n = wdb.skip_entries(list(thai_items), reason=reason)
        console.print(f"[yellow]Marked {n} item(s) as skipped.[/yellow]")


@cli.command("add")
@click.argument("thai_items", nargs=-1, required=True)
@click.option("--kind", type=click.Choice(["auto", "vocab", "phrase"]), default="auto", show_default=True)
@click.option("--level", type=click.Choice(["A1", "A2"]), default="A1", show_default=True)
@click.option("--stage", type=click.IntRange(1, 7), default=None)
@click.option("--speaker", type=click.Choice(["male", "female"]), default="male", show_default=True)
@click.option("--provider", "-p", type=_PROVIDER_CHOICE, envvar="THAI_ANKI_PROVIDER", default="anthropic", show_default=True)
@click.option("--model", default=None, help="Override provider default model.")
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
@click.option("--cache-db", default=DEFAULT_CARD_CACHE, show_default=True)
@click.option("--no-build", is_flag=True, help="Only add & cache in SQLite without writing an .apkg.")
@click.option("--with-audio/--no-audio", default=True, show_default=True)
@click.option("--deck-name", default=DEFAULT_DECK_NAME, show_default=True)
@click.option("-o", "--output", default=None, help="Output .apkg path.")
def add_cmd(
    thai_items: Tuple[str, ...],
    kind: str,
    level: str,
    stage: Optional[int],
    speaker: str,
    provider: str,
    model: Optional[str],
    db: str,
    cache_db: str,
    no_build: bool,
    with_audio: bool,
    deck_name: str,
    output: Optional[str],
):
    """Add new Thai words or phrases from daily life, generate via chosen provider, and write APKG."""
    with ThaiWordDB(db) as wdb, ThaiCardCache(cache_db) as cache:
        wdb.ensure_seeded()
        records = [
            wdb.add_user_entry(t, entry_kind=kind, level=level, stage=stage, speaker=speaker)
            for t in thai_items
        ]
        try:
            ok, failed = run_vocab_generation(
                records,
                cache,
                provider=provider,
                model=model,
                workers=1,
                progress_callback=console.print,
            )
        except FatalAPIError as exc:
            console.print(f"[bold red]Fatal provider error:[/bold red] {exc}")
            sys.exit(1)

        if failed:
            console.print(f"[yellow]Failed ({len(failed)}): {', '.join(failed)}[/yellow]")
        if no_build or ok == 0:
            return

        cached_map = cache.get_batch([r.key for r in records])
        apkg_path = build_apkg(
            list(records),
            cached_map,
            deck_name=deck_name,
            output_path=output,
            with_audio=with_audio,
            progress_callback=console.print,
        )
        console.print(f"[bold green]Wrote supplementary deck:[/bold green] {apkg_path}")


@cli.command("generate")
@click.option("--stage", "-s", multiple=True, type=click.IntRange(0, 7), help="Stage(s) 0..7 to generate (repeatable).")
@click.option("--level", type=click.Choice(["a1", "a2", "a2-only", "script", "all"], case_sensitive=False), default=None)
@click.option("--range", "rank_range", nargs=2, type=int, default=None, help="Vocab frequency rank range START END.")
@click.option("--category", "-c", default=None, help="Filter by category (e.g. food_cafe, admin, home_repairs).")
@click.option("--include-script/--no-script", default=True, show_default=True, help="Also generate SVG/lookalike mnemonics for consonants & vowels.")
@click.option("-n", "--limit", default=None, type=int, help="Cap number of items generated in this run.")
@click.option("--refresh", is_flag=True, help="Regenerate missing + outdated cards (resumable).")
@click.option("--force", is_flag=True, help="Regenerate ALL matching items unconditionally.")
@click.option("--provider", "-p", type=_PROVIDER_CHOICE, envvar="THAI_ANKI_PROVIDER", default="anthropic", show_default=True, help="LLM backend: anthropic, agy (Google One CLI), or gemini (AI Studio).")
@click.option("--model", default=None, help="Model override (defaults to claude-opus-5-5, agy default, or gemini-pro-latest).")
@click.option("--batch-size", default=None, type=click.IntRange(1, 20), help="Items per prompt call (default: 1 anthropic, 6 agy, 4 gemini).")
@click.option("--workers", "-j", default=1, show_default=True, type=click.IntRange(1, 32))
@click.option("--delay", default=0.0, show_default=True, type=float)
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
@click.option("--cache-db", default=DEFAULT_CARD_CACHE, show_default=True)
@click.option("-y", "--yes", is_flag=True, help="Skip confirmation prompt.")
def generate_cmd(
    stage: Tuple[int, ...],
    level: Optional[str],
    rank_range: Optional[Tuple[int, int]],
    category: Optional[str],
    include_script: bool,
    limit: Optional[int],
    refresh: bool,
    force: bool,
    provider: str,
    model: Optional[str],
    batch_size: Optional[int],
    workers: int,
    delay: float,
    db: str,
    cache_db: str,
    yes: bool,
):
    """Generate/refresh cards in `thai_card_cache.sq3` via `anthropic`, `agy`, or `gemini`."""
    try:
        prov, api_model, cache_model = resolve_provider_model(provider, model)
    except FatalAPIError as exc:
        console.print(f"[bold red]Configuration error:[/bold red] {exc}")
        sys.exit(1)

    ready, detail = check_provider_ready(prov)
    if not ready:
        console.print(f"[bold red]Provider '{prov}' is not ready:[/bold red] {detail}")
        console.print("Run `python -m thai_anki providers` to view all available backends.")
        sys.exit(1)

    stages = _resolve_stages(stage, level)
    v_sha = prompt_fingerprint("vocab")
    s_sha = prompt_fingerprint("script")
    eff_batch = batch_size or PROVIDER_DEFAULT_BATCH_SIZE[prov]

    with ThaiWordDB(db) as wdb, ThaiCardCache(cache_db) as cache:
        wdb.ensure_seeded()

        all_recs = (
            [] if (level and level.lower() == "script")
            else wdb.query_entries(stages=stages, rank_range=rank_range, category=category)
        )
        v_keys = [r.key for r in all_recs]
        v_miss, v_out = cache.freshness(v_keys, cache_model, v_sha)
        if force:
            todo_keys = set(v_keys)
        elif refresh:
            todo_keys = set(v_miss) | set(v_out)
        else:
            todo_keys = set(v_miss)
        todo_recs = [r for r in all_recs if r.key in todo_keys]
        if limit is not None:
            todo_recs = todo_recs[:limit]

        todo_scripts = []
        if include_script and rank_range is None and category is None:
            cand_scripts = [
                it for it in get_script_items(stages) if it.item_type in ("consonant", "vowel")
            ]
            s_keys = [it.key for it in cand_scripts]
            s_miss, s_out = cache.freshness(s_keys, cache_model, s_sha)
            s_todo = set(s_keys) if force else (set(s_miss) | set(s_out) if refresh else set(s_miss))
            todo_scripts = [it for it in cand_scripts if it.key in s_todo]

        if not todo_recs and not todo_scripts:
            console.print(
                f"[green]All cards in scope are already current for {cache_model}. Nothing to generate.[/green]"
            )
            return

        console.print(
            f"Scope to generate via [bold]{prov}[/bold] (model=[bold]{api_model}[/bold], "
            f"batch_size={eff_batch}, workers={workers}): "
            f"[cyan]{len(todo_recs)}[/cyan] vocab/phrase card(s), "
            f"[cyan]{len(todo_scripts)}[/cyan] script mnemonic(s)."
        )
        if not yes and not click.confirm(f"Proceed with {prov} generation?", default=True):
            console.print("[yellow]Cancelled.[/yellow]")
            return

        failed_all: List[str] = []
        try:
            if todo_scripts:
                _, s_fail = run_script_generation(
                    todo_scripts,
                    cache,
                    provider=prov,
                    model=api_model,
                    progress_callback=console.print,
                )
                failed_all.extend(s_fail)
            if todo_recs:
                _, v_fail = run_vocab_generation(
                    todo_recs,
                    cache,
                    provider=prov,
                    model=api_model,
                    workers=workers,
                    batch_size=eff_batch,
                    delay=delay,
                    progress_callback=console.print,
                )
                failed_all.extend(v_fail)
        except FatalAPIError as exc:
            console.print(f"\n[bold red]STOPPED on provider/account error:[/bold red] {exc}")
            console.print("Cards completed so far are saved in cache. Re-run with `--refresh` to resume.")
            sys.exit(1)

        if failed_all:
            console.print(
                f"\n[yellow]{len(failed_all)} item(s) failed validation/API and kept prior state: "
                f"{', '.join(failed_all[:15])}[/yellow]"
            )
            sys.exit(1)
        console.print("[bold green]Generation complete![/bold green]")


@cli.command("build-deck")
@click.option("--stage", "-s", multiple=True, type=click.IntRange(0, 7), help="Stage(s) 0..7 to include (repeatable).")
@click.option("--level", type=click.Choice(["a1", "a2", "a2-only", "script", "all"], case_sensitive=False), default="a1", show_default=True)
@click.option("--range", "rank_range", nargs=2, type=int, default=None, help="Vocab frequency rank range START END.")
@click.option("--category", "-c", default=None, help="Filter vocab/phrases by category.")
@click.option("--deck-name", default=DEFAULT_DECK_NAME, show_default=True)
@click.option("--with-audio/--no-audio", default=True, show_default=True, help="Embed Edge-TTS Thai neural MP3 audio.")
@click.option("--audio-examples/--no-audio-examples", default=True, show_default=True, help="Also synthesize TTS for example sentences.")
@click.option("--voice", default=DEFAULT_TH_MALE_VOICE, show_default=True, help="Default headword TTS voice.")
@click.option("--audio-dir", default=DEFAULT_AUDIO_DIR, show_default=True)
@click.option("--image-dir", default=DEFAULT_IMAGE_DIR, show_default=True)
@click.option("--generate-missing", is_flag=True, help="Generate uncached items before building.")
@click.option("--refresh", is_flag=True, help="Regenerate missing + outdated items before building.")
@click.option("--force", is_flag=True, help="Regenerate ALL items in scope before building.")
@click.option("--provider", "-p", type=_PROVIDER_CHOICE, envvar="THAI_ANKI_PROVIDER", default="anthropic", show_default=True)
@click.option("--model", default=None, help="Model override when generating.")
@click.option("--batch-size", default=None, type=click.IntRange(1, 20))
@click.option("--workers", "-j", default=1, show_default=True, type=click.IntRange(1, 32))
@click.option("--db", default=DEFAULT_WORD_DB, show_default=True)
@click.option("--cache-db", default=DEFAULT_CARD_CACHE, show_default=True)
@click.option("-y", "--yes", is_flag=True)
@click.option("-o", "--output", default="thai_from_scratch_ru.apkg", show_default=True)
def build_deck_cmd(
    stage: Tuple[int, ...],
    level: Optional[str],
    rank_range: Optional[Tuple[int, int]],
    category: Optional[str],
    deck_name: str,
    with_audio: bool,
    audio_examples: bool,
    voice: str,
    audio_dir: str,
    image_dir: str,
    generate_missing: bool,
    refresh: bool,
    force: bool,
    provider: str,
    model: Optional[str],
    batch_size: Optional[int],
    workers: int,
    db: str,
    cache_db: str,
    yes: bool,
    output: str,
):
    """Assemble an interleaved multi-model `.apkg` deck from SQLite cache (+ free Edge-TTS)."""
    if generate_missing or refresh or force:
        ctx = click.get_current_context()
        ctx.invoke(
            generate_cmd,
            stage=stage,
            level=level,
            rank_range=rank_range,
            category=category,
            include_script=True,
            limit=None,
            refresh=refresh,
            force=force,
            provider=provider,
            model=model,
            batch_size=batch_size,
            workers=workers,
            delay=0.0,
            db=db,
            cache_db=cache_db,
            yes=yes,
        )

    stages = _resolve_stages(stage, level)
    _, _, cache_model = resolve_provider_model(provider, model)
    v_sha = prompt_fingerprint("vocab")

    with ThaiWordDB(db) as wdb, ThaiCardCache(cache_db) as cache:
        wdb.ensure_seeded()

        include_curriculum = rank_range is None and category is None
        script_items = get_script_items(stages) if include_curriculum else []
        grammar_cards = (
            [] if (level and level.lower() == "script")
            else (get_grammar_cards(stages) if include_curriculum else [])
        )
        word_records = (
            [] if (level and level.lower() == "script")
            else wdb.query_entries(stages=stages, rank_range=rank_range, category=category)
        )

        units = build_interleaved_curriculum(script_items, grammar_cards, word_records)
        if not units:
            console.print("[yellow]No items matched the requested filters.[/yellow]")
            return

        all_keys = [u.key for u in units if not hasattr(u, "formula")]
        cached_map = cache.get_batch(all_keys)

        apkg_path = build_apkg(
            units,
            cached_map,
            deck_name=deck_name,
            output_path=output,
            with_audio=with_audio,
            audio_examples=audio_examples,
            audio_dir=audio_dir,
            image_dir=image_dir,
            default_voice=voice,
            progress_callback=console.print,
        )

        console.print(
            f"\n[bold green]Built {apkg_path}[/bold green] — "
            f"{len(units)} interleaved notes "
            f"({len(script_items)} script/ear, {len(grammar_cards)} grammar, {len(word_records)} vocab/phrases)."
        )

        if word_records:
            v_miss, v_out = cache.freshness([r.key for r in word_records], cache_model, v_sha)
            if v_miss:
                stage_hint = (
                    " ".join(f"-s {s}" for s in stages)
                    if stage else (f"--level {level}" if level else "")
                )
                console.print(
                    f"[yellow]WARNING: {len(v_miss)} vocab/phrase card(s) are not yet in LLM cache "
                    f"(built with deterministic seed fallback). To enrich via Google One (`agy`) or API:\n"
                    f"  python -m thai_anki generate -p agy {stage_hint} --refresh -j 2 -y\n"
                    f"  python -m thai_anki generate -p gemini {stage_hint} --refresh -j 8 -y\n"
                    f"  python -m thai_anki generate -p anthropic {stage_hint} --refresh -j 16 -y[/yellow]"
                )
