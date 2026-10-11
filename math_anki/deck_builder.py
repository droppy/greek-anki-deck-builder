"""Assemble math problems + cached hints into an Anki APKG deck."""
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import genanki

from .config import (
    CARD_AFMT,
    CARD_AFMT_TYPEIN,
    CARD_CSS,
    CARD_QFMT,
    CARD_QFMT_TYPEIN,
    DEFAULT_IMAGE_DIR,
    FIELDS,
)


def deck_id_from_name(name: str) -> int:
    """Generate a stable deck ID from a name."""
    h = int(hashlib.sha256(name.encode()).hexdigest()[:12], 16)
    return h


def _model_id_from_name(name: str) -> int:
    """Generate a stable model ID from a name."""
    h = int(hashlib.sha256(f"model:{name}".encode()).hexdigest()[:12], 16)
    return h


def get_math_model(deck_name: str = "Kids Math", type_in: bool = False) -> genanki.Model:
    """Create the genanki Model for math cards.

    ``type_in`` only swaps the template HTML (to add a ``{{type:Answer}}`` box);
    the model id, field list, and single template name are IDENTICAL either way,
    so re-importing a deck after flipping this flag updates cards in place and
    PRESERVES the child's review progress.
    """
    return genanki.Model(
        _model_id_from_name(deck_name),
        f"{deck_name} Model",
        fields=[{"name": name} for name in FIELDS],
        templates=[
            {
                "name": "Math Card",
                "qfmt": CARD_QFMT_TYPEIN if type_in else CARD_QFMT,
                "afmt": CARD_AFMT_TYPEIN if type_in else CARD_AFMT,
            }
        ],
        css=CARD_CSS,
    )


def _render_svgs(problems, image_dir, progress_callback=None) -> Dict[str, Path]:
    """Render any problems carrying an SVG (visual cards) to PNGs.

    Reuses the russian_abc Playwright renderer. Returns {image_key: Path}.
    Problems without an ``svg`` attribute (the common case) are skipped.
    """
    items = []
    seen = set()
    for p in problems:
        svg = getattr(p, "svg", None)
        if not svg:
            continue
        key = p.image_key
        if key in seen:
            continue
        seen.add(key)
        items.append({"key": key, "svg": svg})

    if not items:
        return {}

    from russian_abc.svg_renderer import render_svgs_batch

    if progress_callback:
        progress_callback(f"Rendering {len(items)} visual illustrations to PNG...")
    return render_svgs_batch(items, image_dir, progress_callback=progress_callback)


def build_note_data(problem, hint_data: Optional[dict]) -> dict:
    """Build a note data dict from a problem and its cached hint."""
    hint = ""
    fun_fact = ""
    if hint_data:
        hint = hint_data.get("hint") or ""
        fun_fact = hint_data.get("fun_fact") or ""

    return {
        "problem": problem.problem_html,
        "answer": problem.answer_html,
        "hint": hint,
        "funfact": fun_fact,
    }


def build_apkg(
    problems: List,
    hints: Dict[str, dict],
    deck_name: str = "Kids Math",
    output_path: Optional[str | Path] = None,
    tags: Optional[List[str]] = None,
    image_dir: str | Path = DEFAULT_IMAGE_DIR,
    type_in: Optional[bool] = None,
    progress_callback=None,
) -> Path:
    """Build an APKG file from problems and cached hints.

    Args:
        problems: List of problem objects (already ordered).
        hints: Dict mapping problem.key -> hint_data dict.
        deck_name: Name for the Anki deck.
        output_path: Output file path (auto-generated if None).
        tags: Optional tags to apply to all cards.
        image_dir: Directory for rendered visual-card PNGs.
        type_in: Add a type-the-answer box. ``None`` (default) auto-enables it
            only when EVERY answer is plain text (no HTML) — i.e. integer/missing
            decks where comparing typed input is clean. Fraction/visual/compare
            answers carry HTML, so type-in stays off for them.
        progress_callback: Optional progress reporter.

    Returns:
        Path to the generated .apkg file.
    """
    if output_path is None:
        ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        output_path = Path(f"math_deck_{ts}.apkg")
    else:
        output_path = Path(output_path)

    # Auto-detect: type-in only makes sense when the answer is plain text, so a
    # {{type:Answer}} comparison isn't matched against HTML markup.
    if type_in is None:
        type_in = all("<" not in p.answer_html for p in problems)

    # Render visual-card SVGs (no-op when there are none).
    rendered = _render_svgs(problems, image_dir, progress_callback)

    model = get_math_model(deck_name, type_in=type_in)
    did = deck_id_from_name(deck_name)
    deck = genanki.Deck(did, deck_name)

    base_tags = tags or []
    media_files: List[str] = []

    for problem in problems:
        hint_data = hints.get(problem.key)
        note_data = build_note_data(problem, hint_data)

        # Collect the rendered image (if this is a visual card).
        img_key = getattr(problem, "image_key", None)
        if img_key and img_key in rendered:
            abs_path = str(rendered[img_key].resolve())
            if abs_path not in media_files and rendered[img_key].exists():
                media_files.append(abs_path)

        # Per-card tags
        card_tags = list(base_tags)
        card_tags.append(f"level::{problem.level}")
        card_tags.append(f"kind::{problem.kind}")
        card_tags.append(f"op::{problem.op}")
        frac_op = getattr(problem, "frac_op", None)
        if frac_op:
            card_tags.append(f"frac_op::{frac_op}")
        if hint_data and hint_data.get("difficulty"):
            card_tags.append(f"difficulty::{hint_data['difficulty']}")

        note = genanki.Note(
            model=model,
            fields=[
                note_data["problem"],
                note_data["answer"],
                note_data["hint"],
                note_data["funfact"],
            ],
            tags=card_tags,
            # Stable GUID from problem key + deck name
            guid=genanki.guid_for(problem.key, deck_name),
            # New-card position: Anki introduces new cards in this order
            due=getattr(problem, "position", 0),
        )
        deck.add_note(note)

    genanki.Package(deck, media_files=media_files).write_to_file(str(output_path))
    return output_path
