"""Assemble English C1+ cards into an Anki APKG deck."""
import hashlib
import html
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import genanki

from anki_common.anki_ids import deck_id_from_name, model_id_from_name as _model_id_from_name
from anki_common.tts import DEFAULT_EN_VOICE
from .config import (
    CARD1_AFMT, CARD1_QFMT, CARD2_AFMT, CARD2_QFMT,
    CARD_CSS, DEFAULT_AUDIO_DIR, FIELDS,
)
from .generator import GeneratedCard
from .normalizer import normalize_english


def _safe_audio_key(norm_word: str) -> str:
    """Build a collision-free, filesystem-safe audio key from a normalized English entry."""
    clean = norm_word.strip().lower()
    safe = re.sub(r"[^a-z0-9-]+", "_", clean).strip("_")
    if not safe or len(safe) > 60 or safe.replace("_", " ") != clean:
        h = hashlib.md5(clean.encode("utf-8")).hexdigest()[:8]
        safe = f"{safe[:50]}_{h}" if safe else h
    return f"en_{safe}"


LANG_NAMES = {
    "ru": "RU", "th": "TH", "en": "EN", "zh": "ZH", "ja": "JA",
    "ko": "KO", "vi": "VI", "es": "ES", "fr": "FR", "de": "DE",
}


def get_english_model(deck_name: str = "English C1+", lang: str = "ru") -> genanki.Model:
    lang_label = LANG_NAMES.get(lang, lang.upper())
    return genanki.Model(
        _model_id_from_name(deck_name),
        f"{deck_name} Model",
        fields=[{"name": n} for n in FIELDS],
        templates=[
            {
                "name": f"Recognition (EN → {lang_label})",
                "qfmt": CARD1_QFMT,
                "afmt": CARD1_AFMT,
            },
            {
                "name": f"Recall ({lang_label} → EN)",
                "qfmt": CARD2_QFMT,
                "afmt": CARD2_AFMT,
            },
        ],
        css=CARD_CSS,
    )


def build_note_data(
    norm_word: str,
    card: GeneratedCard,
    audio_files: Optional[Dict[str, Path]] = None,
) -> tuple:
    """Build note field dict and media list for one English card."""
    note_data = card.to_note_dict()
    media: List[Path] = []
    word_html = html.escape(card.word, quote=False)

    if audio_files:
        ap = audio_files.get(_safe_audio_key(norm_word))
        if ap and ap.exists():
            word_html += f" [sound:{ap.name}]"
            media.append(ap)

    note_data["word"] = word_html
    return note_data, media


def build_apkg(
    cards: Dict[str, GeneratedCard],
    deck_name: str = "English C1+",
    output_path: Optional[str | Path] = None,
    tags: Optional[List[str]] = None,
    lang: str = "ru",
    with_audio: bool = False,
    audio_dir: str | Path = DEFAULT_AUDIO_DIR,
    tts_voice: str = DEFAULT_EN_VOICE,
    tts_rate: str = "+0%",
    progress_callback=None,
) -> Path:
    """Build an APKG file from generated cards (with optional English TTS audio).

    Args:
        cards: Dict mapping normalized word -> GeneratedCard.
        deck_name: Name for the Anki deck.
        output_path: Output file path.
        tags: Base tags to apply to all cards.

    Returns:
        Path to the generated .apkg file.
    """
    if output_path is None:
        ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        output_path = Path(f"english_c1_{ts}.apkg")
    else:
        output_path = Path(output_path)

    audio_files: Dict[str, Path] = {}
    if with_audio and cards:
        from anki_common.tts import generate_tts_batch

        tts_items = [
            {"key": _safe_audio_key(norm_word), "text": card.word}
            for norm_word, card in cards.items()
        ]
        audio_files = generate_tts_batch(
            tts_items,
            audio_dir,
            voice=tts_voice,
            rate=tts_rate,
            progress_callback=progress_callback,
        )

    model = get_english_model(deck_name, lang=lang)
    deck = genanki.Deck(deck_id_from_name(deck_name), deck_name)
    base_tags = tags or []
    media_files: List[str] = []
    media_seen: set[str] = set()

    import random
    items = list(cards.items())
    random.shuffle(items)

    for position, (norm_word, card) in enumerate(items, start=1):
        note_data, note_media = build_note_data(
            norm_word, card, audio_files=audio_files
        )

        for mf in note_media:
            if mf.exists():
                abs_path = str(mf.resolve())
                if abs_path not in media_seen:
                    media_seen.add(abs_path)
                    media_files.append(abs_path)

        card_tags = list(base_tags)
        if card.part_of_speech:
            card_tags.append(f"pos::{card.part_of_speech.replace(' ', '-')}")
        reg = card.register.lower().split("/")[0].strip().replace(" ", "")
        if reg:
            card_tags.append(f"register::{reg}")

        note = genanki.Note(
            model=model,
            fields=[
                note_data["word"],
                note_data["definition"],
                note_data["example"],
                note_data["collocations"],
                note_data["synonyms"],
                note_data["register"],
            ],
            tags=card_tags,
            guid=genanki.guid_for(norm_word, deck_name),
            # Explicit new-card position -- see russian_dict/deck_builder.py. All-zero
            # positions make Anki queue every Recognition card before any Recall card.
            due=position,
        )
        deck.add_note(note)

    genanki.Package(deck, media_files=media_files).write_to_file(str(output_path))
    return output_path
