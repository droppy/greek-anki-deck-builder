"""Multi-Model Single-Deck APKG Assembler for `thai_anki`.

Assembles Script/Ear cards, Grammar SVG cards, Relocation Phrases, and A1/A2
Frequency Vocabulary into ONE unified Anki deck (`Thai from Scratch (RU)`) with:
- Monotonic global `due = 1..N` curriculum interleaving within every stage
- Dual-voice neural TTS via `anki_common.tts.generate_tts_batch`
  (`th-TH-NiwatNeural` male default + `th-TH-PremwadeeNeural` female dialogue/contrasts)
- Batch Playwright SVG→PNG rendering via `anki_common.svg_renderer.render_svgs_batch`
- Embedded `_` prefixed OFL looped & loopless Thai fonts when present in `thai_anki/fonts/`
- Deterministic `genanki.guid_for(item_key, deck_name)` for progress-safe re-imports.
"""
from __future__ import annotations

import hashlib
import html
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple, Union

import genanki

from anki_common.anki_ids import deck_id_from_name, model_id_from_name
from anki_common.tts import DEFAULT_TH_FEMALE_VOICE, DEFAULT_TH_MALE_VOICE

from .config import (
    CARD_CSS,
    DEFAULT_AUDIO_DIR,
    DEFAULT_DECK_NAME,
    DEFAULT_IMAGE_DIR,
    FONTS_DIR,
    GRAMMAR_AFMT,
    GRAMMAR_FIELDS,
    GRAMMAR_QFMT,
    SCRIPT_CARD1_AFMT,
    SCRIPT_CARD1_QFMT,
    SCRIPT_CARD2_AFMT,
    SCRIPT_CARD2_QFMT,
    SCRIPT_FIELDS,
    VOCAB_CARD1_AFMT,
    VOCAB_CARD1_QFMT,
    VOCAB_CARD2_AFMT,
    VOCAB_CARD2_QFMT,
    VOCAB_CARD3_AFMT,
    VOCAB_CARD3_QFMT,
    VOCAB_FIELDS,
)
from .freq_db import WordRecord
from .grammar_presets import GrammarCard
from .phonetics import TONE_INFO, analyze_thai, select_tts_voice
from .script_data import ScriptItem

CurriculumUnit = Union[ScriptItem, GrammarCard, WordRecord]

_CLASS_LABELS_RU = {
    "mid": ("Средний класс", "cls-mid"),
    "high": ("Высокий класс", "cls-high"),
    "low": ("Низкий класс", "cls-low"),
}


def _safe_media_stem(prefix: str, raw_key: str) -> str:
    """Collision-free ASCII filename stem for MP3 and PNG media assets."""
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:12]
    return f"th_{prefix}_{digest}"


def get_script_model(deck_name: str = DEFAULT_DECK_NAME) -> genanki.Model:
    return genanki.Model(
        model_id_from_name(f"{deck_name}:script"),
        f"{deck_name} — Script & Ear",
        fields=[{"name": f} for f in SCRIPT_FIELDS],
        templates=[
            {"name": "Script Decoding", "qfmt": SCRIPT_CARD1_QFMT, "afmt": SCRIPT_CARD1_AFMT},
            {"name": "Ear Calibration", "qfmt": SCRIPT_CARD2_QFMT, "afmt": SCRIPT_CARD2_AFMT},
        ],
        css=CARD_CSS,
    )


def get_grammar_model(deck_name: str = DEFAULT_DECK_NAME) -> genanki.Model:
    return genanki.Model(
        model_id_from_name(f"{deck_name}:grammar"),
        f"{deck_name} — Grammar",
        fields=[{"name": f} for f in GRAMMAR_FIELDS],
        templates=[
            {"name": "Grammar Pattern", "qfmt": GRAMMAR_QFMT, "afmt": GRAMMAR_AFMT},
        ],
        css=CARD_CSS,
    )


def get_vocab_model(deck_name: str = DEFAULT_DECK_NAME) -> genanki.Model:
    return genanki.Model(
        model_id_from_name(f"{deck_name}:vocab"),
        f"{deck_name} — Vocab & Phrases",
        fields=[{"name": f} for f in VOCAB_FIELDS],
        templates=[
            {"name": "Reading (TH → RU)", "qfmt": VOCAB_CARD1_QFMT, "afmt": VOCAB_CARD1_AFMT},
            {"name": "Listening (Audio → TH)", "qfmt": VOCAB_CARD2_QFMT, "afmt": VOCAB_CARD2_AFMT},
            {"name": "Recall (RU → TH)", "qfmt": VOCAB_CARD3_QFMT, "afmt": VOCAB_CARD3_AFMT},
        ],
        css=CARD_CSS,
    )


def build_interleaved_curriculum(
    script_items: List[ScriptItem],
    grammar_cards: List[GrammarCard],
    word_records: List[WordRecord],
) -> List[CurriculumUnit]:
    """Interleave Script, Grammar, Phrases, and Vocabulary stage-by-stage (`0..7`).

    Within each stage:
    - Stages 0..5: Script items are introduced in small waves of 4, immediately
      followed by decodable anchor vocabulary/phrases and stage grammar cards so
      new letters are put to work right away.
    - Stages 6..7: Grammar cards and conversational relocation phrases are woven
      evenly across frequency-ordered vocabulary (~1 phrase every 5 vocab items).
    """
    stages_present = sorted(
        {it.stage for it in script_items}
        | {g.stage for g in grammar_cards}
        | {w.stage for w in word_records}
    )

    ordered: List[CurriculumUnit] = []
    for st in stages_present:
        st_scripts = [it for it in script_items if it.stage == st]
        st_gram = [g for g in grammar_cards if g.stage == st]
        st_phrases = [w for w in word_records if w.stage == st and w.entry_kind == "phrase"]
        st_vocab = [w for w in word_records if w.stage == st and w.entry_kind != "phrase"]

        if st == 0:
            ordered.extend(st_scripts)
            continue

        if st <= 5:
            # Interleave script waves (chunks of 4) with stage vocab, then grammar + phrases
            v_idx = 0
            g_idx = 0
            p_idx = 0
            v_per_wave = max(1, (len(st_vocab) + max(1, len(st_scripts) // 4)) // max(1, (len(st_scripts) + 3) // 4))

            if not st_scripts:
                # User filtered vocab/grammar only
                ordered.extend(st_gram)
                ordered.extend(_weave_lists(st_vocab, st_phrases, ratio=4))
                continue

            for s_start in range(0, len(st_scripts), 4):
                ordered.extend(st_scripts[s_start : s_start + 4])
                # Follow each 4-letter wave with decodable words
                v_end = min(len(st_vocab), v_idx + v_per_wave)
                ordered.extend(st_vocab[v_idx:v_end])
                v_idx = v_end
                # Drop in a grammar card + 1-2 phrases once initial script wave is underway
                if s_start >= 4 and g_idx < len(st_gram):
                    ordered.append(st_gram[g_idx])
                    g_idx += 1
                    if p_idx < len(st_phrases):
                        ordered.extend(st_phrases[p_idx : p_idx + 2])
                        p_idx += 2

            # Append any remaining items from this stage
            while g_idx < len(st_gram) or p_idx < len(st_phrases) or v_idx < len(st_vocab):
                if g_idx < len(st_gram):
                    ordered.append(st_gram[g_idx])
                    g_idx += 1
                if p_idx < len(st_phrases):
                    ordered.extend(st_phrases[p_idx : p_idx + 2])
                    p_idx += 2
                if v_idx < len(st_vocab):
                    ordered.extend(st_vocab[v_idx : v_idx + 4])
                    v_idx += 4
        else:
            # Stages 6 & 7: weave frequency vocab, relocation phrases, and grammar smoothly
            woven_words = _weave_lists(st_vocab, st_phrases, ratio=5)
            if not st_gram:
                ordered.extend(woven_words)
            else:
                step = max(1, len(woven_words) // (len(st_gram) + 1))
                pos = 0
                for g in st_gram:
                    ordered.append(g)
                    nxt = min(len(woven_words), pos + step)
                    ordered.extend(woven_words[pos:nxt])
                    pos = nxt
                ordered.extend(woven_words[pos:])

    return ordered


def _weave_lists(primary: List[WordRecord], secondary: List[WordRecord], ratio: int = 5) -> List[WordRecord]:
    """Weave 1 item from `secondary` after every `ratio` items from `primary`."""
    if not secondary:
        return list(primary)
    if not primary:
        return list(secondary)

    out: List[WordRecord] = []
    p_idx = 0
    s_idx = 0
    while p_idx < len(primary) or s_idx < len(secondary):
        if p_idx < len(primary):
            out.extend(primary[p_idx : p_idx + ratio])
            p_idx += ratio
        if s_idx < len(secondary):
            out.append(secondary[s_idx])
            s_idx += 1
    return out


def _render_tone_chips(syllables: list) -> str:
    esc = html.escape
    chips = []
    whys = []
    for syl in syllables:
        if not isinstance(syl, dict):
            continue
        tone = (syl.get("tone") or "mid").strip().lower()
        tinfo = TONE_INFO.get(tone, TONE_INFO["mid"])
        th_s = esc(str(syl.get("th") or ""))
        ru_s = esc(str(syl.get("ru") or syl.get("paiboon") or ""))
        chips.append(
            f'<span class="tone-chip tone-{tone}">'
            f'{th_s} · {ru_s} {tinfo["icon"]} {tinfo["ru"]}</span>'
        )
        why = (syl.get("tone_why") or "").strip()
        if why:
            whys.append(f"{th_s}: {esc(why)}")
    out = " ".join(chips)
    if whys:
        out += f"<div style='font-size:12px;color:#64748b;margin-top:5px'>{' | '.join(whys)}</div>"
    return out


def build_script_note_fields(
    item: ScriptItem,
    cached: Optional[dict],
    rendered_images: Dict[str, Path],
    audio_files: Dict[str, Path],
) -> Tuple[List[str], List[Path]]:
    esc = html.escape
    media: List[Path] = []

    # Audio clips (primary male + optional female contrast on Stage 0 minimal pairs)
    audio_parts = []
    a_key = _safe_media_stem("scr", item.key)
    if a_key in audio_files and audio_files[a_key].exists():
        ap = audio_files[a_key]
        audio_parts.append(f'<span class="spk-chip spk-male">М</span>[sound:{ap.name}]')
        media.append(ap)
    if item.dual_voice_tts:
        f_key = _safe_media_stem("scrf", item.key)
        if f_key in audio_files and audio_files[f_key].exists():
            fp = audio_files[f_key]
            audio_parts.append(f'<span class="spk-chip spk-female">Ж</span>[sound:{fp.name}]')
            media.append(fp)
    audio_html = " &nbsp; ".join(audio_parts)

    # Phonetics box: class badge + IPA + Russian sound + twin/final
    phon_lines = []
    if item.consonant_class in _CLASS_LABELS_RU:
        lbl, cls_css = _CLASS_LABELS_RU[item.consonant_class]
        phon_lines.append(f'<span class="class-badge {cls_css}">{lbl}</span>')
    phon_lines.append(f"<b>{esc(item.ru_phonetics)}</b> &nbsp; <span style='color:#64748b'>{esc(item.ipa)}</span>")
    extras = []
    if item.name_th:
        extras.append(f"Имя: <b>{esc(item.name_th)}</b>")
    if item.final_sound:
        extras.append(f"Финаль: <b>{esc(item.final_sound)}</b>")
    if item.twin_glyph:
        extras.append(f"Пара/сравнение: <b>{esc(item.twin_glyph)}</b>")
    if extras:
        phon_lines.append(f"<div style='font-size:13px;color:#475569;margin-top:4px'>{' · '.join(extras)}</div>")
    phonetics_html = "<br>".join(phon_lines)

    # Russian title + anchor word
    ru_html = f"<div>{esc(item.ru_title)}</div>"
    if item.anchor_word:
        ru_html += (
            f"<div class='meta-line'>Якорь: <b>{esc(item.anchor_word)}</b> — {esc(item.anchor_ru)}</div>"
        )

    # Mnemonic + articulatory coaching + LLM lookalike note
    mnem_parts = [esc(item.ru_explanation)]
    if cached:
        if cached.get("mnemonic_ru"):
            mnem_parts.append(f"<b>Мнемоника формы:</b> {esc(cached['mnemonic_ru'])}")
        if cached.get("lookalike_warning_ru"):
            mnem_parts.append(f"⚠️ <b>Не путать на вывесках:</b> {esc(cached['lookalike_warning_ru'])}")
    mnemonic_html = "<br><br>".join(p for p in mnem_parts if p)

    # Visual SVG->PNG (with inline SVG fallback if PNG rendering was skipped)
    visual_html = ""
    img_key = _safe_media_stem("svg", item.key)
    if img_key in rendered_images and rendered_images[img_key].exists():
        ip = rendered_images[img_key]
        visual_html = f'<img src="{esc(ip.name)}">'
        media.append(ip)
    else:
        raw_svg = (cached.get("svg") if cached else None) or item.preset_svg
        if raw_svg and "<svg" in raw_svg:
            visual_html = raw_svg

    return [
        esc(item.glyph),
        audio_html,
        phonetics_html,
        ru_html,
        mnemonic_html,
        visual_html,
        esc(item.ear_prompt_ru),
    ], media


def build_grammar_note_fields(
    g: GrammarCard,
    rendered_images: Dict[str, Path],
    audio_files: Dict[str, Path],
) -> Tuple[List[str], List[Path]]:
    esc = html.escape
    media: List[Path] = []

    exp_html = f"<div>{esc(g.explanation_ru)}</div>"
    if g.russian_trap_ru:
        exp_html += f"<div class='trap-box'>⚠️ <b>Ловушка русского языка:</b> {esc(g.russian_trap_ru)}</div>"

    ex_blocks = []
    for idx, ex in enumerate(g.examples):
        spk_cls = "spk-female" if ex.speaker == "female" else "spk-male"
        spk_lbl = "Ж" if ex.speaker == "female" else "М"
        a_key = _safe_media_stem(f"gex{idx}", f"{g.key}:{ex.th}")
        snd = ""
        if a_key in audio_files and audio_files[a_key].exists():
            ap = audio_files[a_key]
            snd = f" [sound:{ap.name}]"
            media.append(ap)
        ex_blocks.append(
            f"<div class='ex-item'>"
            f"<span class='spk-chip {spk_cls}'>{spk_lbl}</span>"
            f"<span class='ex-th'>{esc(ex.th)}</span>{snd}"
            f"<div class='ex-phon'>{esc(ex.phonetics)}</div>"
            f"<div class='ex-ru'>{esc(ex.ru)}</div>"
            f"</div>"
        )

    visual_html = ""
    img_key = _safe_media_stem("svg", g.key)
    if img_key in rendered_images and rendered_images[img_key].exists():
        ip = rendered_images[img_key]
        visual_html = f'<img src="{esc(ip.name)}">'
        media.append(ip)
    elif g.svg and "<svg" in g.svg:
        visual_html = g.svg

    return [
        esc(g.title_ru),
        esc(g.prompt_ru),
        esc(g.formula),
        exp_html,
        "".join(ex_blocks),
        visual_html,
    ], media


def build_vocab_note_fields(
    rec: WordRecord,
    cached: Optional[dict],
    audio_files: Dict[str, Path],
) -> Tuple[List[str], List[Path]]:
    esc = html.escape
    media: List[Path] = []
    analysis = analyze_thai(rec.thai)

    # Headword audio (isolated in ThaiAudio field!)
    audio_html = ""
    w_audio_key = _safe_media_stem("voc", rec.key)
    if w_audio_key in audio_files and audio_files[w_audio_key].exists():
        ap = audio_files[w_audio_key]
        spk_cls = "spk-female" if rec.speaker == "female" else "spk-male"
        spk_lbl = "Ж" if rec.speaker == "female" else "М"
        audio_html = f'<span class="spk-chip {spk_cls}">{spk_lbl}</span>[sound:{ap.name}]'
        media.append(ap)

    # Phonetics field: syllable tone chips + IPA + deterministic ร-exception badges
    phon_parts = []
    if cached and cached.get("syllables"):
        phon_parts.append(_render_tone_chips(cached["syllables"]))
    ipa_str = (cached.get("ipa") if cached else "") or analysis.g2p_ipa
    kham_aan = (cached.get("kham_aan") if cached else "") or ""
    ipa_row = []
    if kham_aan:
        ipa_row.append(f"คำอ่าน: <b>{esc(kham_aan)}</b>")
    if ipa_str:
        ipa_row.append(f"<code>{esc(ipa_str)}</code>")
    if ipa_row:
        phon_parts.append(f"<div style='margin-top:4px;color:#475569;font-size:14px'>{' &nbsp;·&nbsp; '.join(ipa_row)}</div>")

    if cached and cached.get("street_spoken"):
        phon_parts.append(
            f"<div style='margin-top:4px;font-size:13px;color:#0369a1'>"
            f"🗣️ <b>Улица/Бангкок:</b> {esc(cached['street_spoken'])}</div>"
        )

    if analysis.r_rules:
        badges = "".join(
            f'<span class="r-badge" title="{esc(r.detail_ru)}">⚠️ {esc(r.badge_ru)}</span>'
            for r in analysis.r_rules
        )
        phon_parts.append(f"<div>{badges}</div>")
    if not phon_parts:
        phon_parts.append(f"<span style='color:#64748b'>Stage {rec.stage} · {esc(rec.level)}</span>")
    phonetics_html = "".join(phon_parts)

    # Russian translation + metadata + L1 trap
    ru_main = (cached.get("russian") if cached else "") or rec.russian_seed or rec.thai
    ru_html = f"<div>{esc(ru_main)}</div>"
    meta_bits = []
    pos_str = (cached.get("pos_ru") if cached else "") or rec.pos
    if pos_str:
        meta_bits.append(esc(pos_str))
    reg_str = (cached.get("register") if cached else "") or ""
    if reg_str:
        meta_bits.append(esc(reg_str))
    meta_bits.append(f"{esc(rec.level)} · S{rec.stage}")
    clf_str = (cached.get("classifier") if cached else "") or ""
    if clf_str:
        meta_bits.append(f"счётное сл.: {esc(clf_str)}")
    if meta_bits:
        ru_html += f"<div class='meta-line'>{' · '.join(meta_bits)}</div>"

    trap_str = (cached.get("russian_trap") if cached else "") or rec.notes_seed
    if trap_str:
        ru_html += f"<div class='trap-box'>⚠️ {esc(trap_str)}</div>"

    # Components + Mnemonic
    comp_parts = []
    if cached:
        if cached.get("components_ru"):
            comp_parts.append(f"🧩 <b>Разбор корней:</b> {esc(cached['components_ru'])}")
        if cached.get("mnemonic_ru"):
            comp_parts.append(f"💡 <b>Ассоциация:</b> {esc(cached['mnemonic_ru'])}")
    components_html = "<br>".join(comp_parts)

    # Examples (with per-example gender-matched TTS!)
    ex_blocks = []
    examples = (cached.get("examples") if cached else None) or []
    for idx, ex in enumerate(examples):
        if not isinstance(ex, dict) or not ex.get("th"):
            continue
        spk = (ex.get("speaker") or "male").strip().lower()
        spk_cls = "spk-female" if spk == "female" else "spk-male"
        spk_lbl = "Ж" if spk == "female" else "М"
        ctx = (ex.get("context") or "").strip()
        ctx_html = f" <span style='font-size:11px;color:#94a3b8'>[{esc(ctx)}]</span>" if ctx else ""
        ex_audio_key = _safe_media_stem(f"vex{idx}", f"{rec.key}:{ex['th']}")
        snd = ""
        if ex_audio_key in audio_files and audio_files[ex_audio_key].exists():
            ap = audio_files[ex_audio_key]
            snd = f" [sound:{ap.name}]"
            media.append(ap)
        phon_line = (
            f"<div class='ex-phon'>{esc(ex['phon_ru'])}</div>"
            if ex.get("phon_ru") else ""
        )
        ex_blocks.append(
            f"<div class='ex-item'>"
            f"<span class='spk-chip {spk_cls}'>{spk_lbl}</span>"
            f"<span class='ex-th'>{esc(ex['th'])}</span>{snd}{ctx_html}"
            f"{phon_line}"
            f"<div class='ex-ru'>{esc(ex.get('ru', ''))}</div>"
            f"</div>"
        )

    recall_str = "1" if rec.recall_flag else ""

    return [
        esc(rec.thai),
        audio_html,
        phonetics_html,
        ru_html,
        components_html,
        "".join(ex_blocks),
        "",
        recall_str,
    ], media


def collect_embedded_fonts() -> List[Path]:
    """Collect any `_`-prefixed `.ttf` / `.woff2` Thai fonts in `thai_anki/fonts/`."""
    if not FONTS_DIR.exists():
        return []
    fonts: List[Path] = []
    for ext in ("*.ttf", "*.otf", "*.woff2"):
        for p in sorted(FONTS_DIR.glob(ext)):
            if p.stat().st_size > 0:
                fonts.append(p)
    return fonts


def build_apkg(
    units: List[CurriculumUnit],
    cached_cards: Dict[str, dict],
    deck_name: str = DEFAULT_DECK_NAME,
    output_path: Optional[str | Path] = None,
    with_audio: bool = True,
    audio_examples: bool = True,
    audio_dir: str | Path = DEFAULT_AUDIO_DIR,
    image_dir: str | Path = DEFAULT_IMAGE_DIR,
    default_voice: str = DEFAULT_TH_MALE_VOICE,
    word_rate: str = "-15%",
    sentence_rate: str = "-5%",
    base_tags: Optional[List[str]] = None,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Path:
    """Package an interleaved list of `CurriculumUnit`s into a single `.apkg`."""
    if output_path is None:
        ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        output_path = Path(f"thai_from_scratch_{ts}.apkg")
    else:
        output_path = Path(output_path)

    # 1. Collect all SVGs (preset tone contours, grammar Lego diagrams, cached script SVGs)
    svg_items: List[dict] = []
    for u in units:
        if isinstance(u, ScriptItem):
            cached = cached_cards.get(u.key) or {}
            svg = cached.get("svg") or u.preset_svg
            if svg:
                svg_items.append({"key": _safe_media_stem("svg", u.key), "svg": svg})
        elif isinstance(u, GrammarCard) and u.svg:
            svg_items.append({"key": _safe_media_stem("svg", u.key), "svg": u.svg})

    rendered_images: Dict[str, Path] = {}
    if svg_items:
        from anki_common.svg_renderer import render_svgs_batch

        try:
            rendered_images = render_svgs_batch(
                svg_items, image_dir, width=480, height=260, transparent=False,
                progress_callback=progress_callback,
            )
        except Exception as exc:
            if progress_callback:
                progress_callback(
                    f"[yellow]Warning: SVG→PNG rendering skipped ({exc}). Cards will build without PNG diagrams.[/yellow]"
                )

    # 2. Collect all TTS requests (carrier letters, dual-voice minimal pairs, words, examples)
    audio_files: Dict[str, Path] = {}
    if with_audio:
        from anki_common.tts import generate_tts_batch

        tts_items: List[dict] = []
        for u in units:
            if isinstance(u, ScriptItem):
                if u.tts_text:
                    tts_items.append({
                        "key": _safe_media_stem("scr", u.key),
                        "text": u.tts_text,
                        "voice": default_voice,
                        "rate": word_rate,
                    })
                if u.dual_voice_tts:
                    tts_items.append({
                        "key": _safe_media_stem("scrf", u.key),
                        "text": u.dual_voice_tts,
                        "voice": DEFAULT_TH_FEMALE_VOICE,
                        "rate": word_rate,
                    })
            elif isinstance(u, GrammarCard) and audio_examples:
                for idx, ex in enumerate(u.examples):
                    tts_items.append({
                        "key": _safe_media_stem(f"gex{idx}", f"{u.key}:{ex.th}"),
                        "text": ex.th,
                        "voice": select_tts_voice(ex.th, ex.speaker, default_voice=default_voice),
                        "rate": sentence_rate,
                    })
            elif isinstance(u, WordRecord):
                spoken_head = u.tts_override or u.thai
                rate = sentence_rate if u.entry_kind == "phrase" else word_rate
                tts_items.append({
                    "key": _safe_media_stem("voc", u.key),
                    "text": spoken_head,
                    "voice": select_tts_voice(u.thai, u.speaker, default_voice=default_voice),
                    "rate": rate,
                })
                if audio_examples:
                    cached = cached_cards.get(u.key) or {}
                    for idx, ex in enumerate(cached.get("examples") or []):
                        if isinstance(ex, dict) and (ex.get("th") or "").strip():
                            th_sent = ex["th"].strip()
                            tts_items.append({
                                "key": _safe_media_stem(f"vex{idx}", f"{u.key}:{th_sent}"),
                                "text": th_sent,
                                "voice": select_tts_voice(
                                    th_sent, ex.get("speaker"), default_voice=default_voice
                                ),
                                "rate": sentence_rate,
                            })

        if tts_items:
            audio_files = generate_tts_batch(
                tts_items,
                audio_dir,
                voice=default_voice,
                rate=word_rate,
                progress_callback=progress_callback,
            )

    # 3. Assemble unified Deck with 3 deterministic Models and monotonic `due`
    script_model = get_script_model(deck_name)
    grammar_model = get_grammar_model(deck_name)
    vocab_model = get_vocab_model(deck_name)
    deck = genanki.Deck(deck_id_from_name(deck_name), deck_name)

    media_files: List[str] = []
    media_seen = set()

    for font_path in collect_embedded_fonts():
        abs_fp = str(font_path.resolve())
        if abs_fp not in media_seen:
            media_seen.add(abs_fp)
            media_files.append(abs_fp)

    tags_prefix = list(base_tags or [])

    for due_pos, u in enumerate(units, start=1):
        if isinstance(u, ScriptItem):
            fields, note_media = build_script_note_fields(
                u, cached_cards.get(u.key), rendered_images, audio_files
            )
            tags = tags_prefix + [f"stage::{u.stage}", f"kind::{u.item_type}"]
            if u.consonant_class:
                tags.append(f"class::{u.consonant_class}")
            note = genanki.Note(
                model=script_model,
                fields=fields,
                tags=tags,
                guid=genanki.guid_for(u.key, deck_name),
                due=due_pos,
            )
        elif isinstance(u, GrammarCard):
            fields, note_media = build_grammar_note_fields(u, rendered_images, audio_files)
            tags = tags_prefix + [f"stage::{u.stage}", "kind::grammar"]
            note = genanki.Note(
                model=grammar_model,
                fields=fields,
                tags=tags,
                guid=genanki.guid_for(u.key, deck_name),
                due=due_pos,
            )
        else:
            fields, note_media = build_vocab_note_fields(
                u, cached_cards.get(u.key), audio_files
            )
            tags = tags_prefix + [
                f"stage::{u.stage}",
                f"level::{u.level}",
                f"kind::{u.entry_kind}",
                f"cat::{u.category}",
            ]
            if u.pos:
                tags.append(f"pos::{u.pos}")
            note = genanki.Note(
                model=vocab_model,
                fields=fields,
                tags=tags,
                guid=genanki.guid_for(u.key, deck_name),
                due=due_pos,
            )

        for mf in note_media:
            if mf.exists():
                abs_mp = str(mf.resolve())
                if abs_mp not in media_seen:
                    media_seen.add(abs_mp)
                    media_files.append(abs_mp)

        deck.add_note(note)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck, media_files=media_files).write_to_file(str(output_path))
    return output_path
