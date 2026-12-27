"""Configuration, 8-Stage Curriculum Metadata, Anki Note Schemas & CSS for `thai_anki`."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

from anki_common import DEFAULT_OPUS_MODEL

DEFAULT_WORD_DB = "thai_words.sq3"
DEFAULT_CARD_CACHE = "thai_card_cache.sq3"
DEFAULT_AUDIO_DIR = "thai_ru_audio"
DEFAULT_IMAGE_DIR = "thai_ru_images"
DEFAULT_DECK_NAME = "Thai from Scratch (RU)"
DEFAULT_MODEL = DEFAULT_OPUS_MODEL  # "claude-opus-5-5"
FONTS_DIR = Path(__file__).parent / "fonts"

# ── 8-Stage Adult Spiral Curriculum Definitions ───────────────────────
STAGES: Dict[int, dict] = {
    0: {
        "name": "Ear & Articulatory Calibration",
        "cefr": "A0",
        "focus": "5 тонов, придыхание (п vs пʰ), долгота гласных, неразмыкаемые -p̚/-t̚/-k̚, начальный ง",
    },
    1: {
        "name": "Mid-Class Core + Long Vowels + 4 Tone Marks",
        "cefr": "A1.1",
        "focus": "7 средних согласных (ก จ ด ต บ ป อ) + 8 долгих гласных + знаки ่ ้ ๊ ๋ (1:1!) + первые слова",
    },
    2: {
        "name": "Sonorants + Leading ห + Short/Live Vowels + Basic SVO",
        "cefr": "A1.2",
        "focus": "7 сонорных (ง น ม ย ร ล ว) + ห นำ + краткие/скрытые гласные + живой/мёртвый слог + SVO, ครับ/ค่ะ, вопросы",
    },
    3: {
        "name": "Twin High/Low Pairs + Diphthongs + Time & Money",
        "cefr": "A1.3",
        "focus": "7 пар близнецов (ข/ค ฉ/ช ถ/ท ผ/พ ฝ/ฟ ส/ซ ฮ) + дифтонги + времена (จะ/กำลัง/แล้ว) + числа, หมื่น, часы",
    },
    4: {
        "name": "8 Final Families + Clusters + Complete ร Exception Matrix",
        "cefr": "A1.4",
        "focus": "8 финалей (แม่สะกด) + кластеры + все 7 правил/исключений ร (ทร→с, немая ร, รร, -ร→-н, ร์, ฤ) + классификаторы и 3 «быть/мочь»",
    },
    5: {
        "name": "Pali/Sanskrit Consonants via Everyday Thailand Words",
        "cefr": "A1.5",
        "focus": "Оставшиеся буквы (ณ ญ ศ ษ ธ ภ ฎ ฏ ฐ ฑ ฒ ฆ ฬ ฌ + ฃ/ฅ) внутри частых слов (คุณ, ภาษา, โทรศัพท์, ธนาคาร) + сериальные глаголы",
    },
    6: {
        "name": "Core CEFR A1 Mastery — Everyday Thailand & Family Life",
        "cefr": "A1",
        "focus": "Базовый частотный словарь A1 + быт с женой и её семьёй, кафе, 7-11, Grab, транспорт, клиника, живые частицы",
    },
    7: {
        "name": "CEFR A2 Expansion — Relocation, Admin & Street Fluency",
        "cefr": "A2",
        "focus": "Переезд и жизнь в Таиланде: аренда, ремонт/кондо, авто, банки, визы/90 дней, словообразование การ-/ความ-/น่า-/ขี้-",
    },
}

# ── Note Type 1: Thai Script & Ear (7 fields, 2 templates) ────────────
SCRIPT_FIELDS = [
    "Glyph",
    "Audio",
    "Phonetics",
    "Russian",
    "Mnemonic",
    "Visual",
    "EarPrompt",
]

SCRIPT_CARD1_QFMT = """\
<div class="card-kind">Письмо и фонетика</div>
<div class="thai-glyph">{{Glyph}}</div>"""

SCRIPT_CARD1_AFMT = """\
<div class="card-kind">Письмо и фонетика</div>
<div class="thai-glyph">{{Glyph}}</div>
<div class="street-font-row">
  <span class="street-chip">Шрифт вывесок (без петель):</span>
  <span class="thai-loopless">{{Glyph}}</span>
</div>
{{#Audio}}<div class="audio-row">{{Audio}}</div>{{/Audio}}
<div class="phonetics-box">{{Phonetics}}</div>
<hr>
<div class="ru-meaning">{{Russian}}</div>
{{#Visual}}<div class="visual">{{Visual}}</div>{{/Visual}}
{{#Mnemonic}}<div class="mnemonic">{{Mnemonic}}</div>{{/Mnemonic}}"""

SCRIPT_CARD2_QFMT = """\
{{#EarPrompt}}
<div class="card-kind">Калибровка слуха (тоны и звуки)</div>
<div class="ear-box">
  <div class="audio-row">{{Audio}}</div>
  <div class="ear-prompt">{{EarPrompt}}</div>
</div>
{{/EarPrompt}}"""

SCRIPT_CARD2_AFMT = SCRIPT_CARD1_AFMT

# ── Note Type 2: Thai Grammar (6 fields, 1 template) ──────────────────
GRAMMAR_FIELDS = [
    "Title",
    "Prompt",
    "Formula",
    "Explanation",
    "Examples",
    "Visual",
]

GRAMMAR_QFMT = """\
<div class="card-kind">Грамматика и конструкция</div>
<div class="grammar-prompt">{{Prompt}}</div>"""

GRAMMAR_AFMT = """\
<div class="card-kind">Грамматика и конструкция</div>
<div class="grammar-title">{{Title}}</div>
<div class="grammar-formula">{{Formula}}</div>
{{#Visual}}<div class="visual">{{Visual}}</div>{{/Visual}}
<div class="grammar-exp">{{Explanation}}</div>
{{#Examples}}<div class="example">{{Examples}}</div>{{/Examples}}"""

# ── Note Type 3: Thai Vocab & Phrases (8 fields, 3 templates) ─────────
# Keeping ThaiAudio separate from Thai ensures:
#   Card 1 (Reading) has a silent front so the learner decodes script + tone;
#   Card 2 (Listening) has an audio-only front for non-tonal ear training;
#   Card 3 (Active Recall RU->TH) is gated by {{#RecallFlag}} (on for A1, off for A2)
#   and never auto-plays Thai audio on the front!
VOCAB_FIELDS = [
    "Thai",
    "ThaiAudio",
    "Phonetics",
    "Russian",
    "Components",
    "Examples",
    "Visual",
    "RecallFlag",
]

VOCAB_CARD1_QFMT = """\
<div class="card-kind">Чтение (TH → RU)</div>
<div class="thai-word">{{Thai}}</div>"""

VOCAB_CARD1_AFMT = """\
<div class="card-kind">Чтение (TH → RU)</div>
<div class="thai-word">{{Thai}}</div>
<div class="street-font-row">
  <span class="street-chip">Вывески / меню:</span>
  <span class="thai-loopless">{{Thai}}</span>
</div>
{{#ThaiAudio}}<div class="audio-row">{{ThaiAudio}}</div>{{/ThaiAudio}}
<div class="phonetics-box">{{Phonetics}}</div>
<hr>
<div class="ru-meaning">{{Russian}}</div>
{{#Components}}<div class="components">{{Components}}</div>{{/Components}}
{{#Visual}}<div class="visual">{{Visual}}</div>{{/Visual}}
{{#Examples}}<div class="example">{{Examples}}</div>{{/Examples}}"""

VOCAB_CARD2_QFMT = """\
{{#ThaiAudio}}
<div class="card-kind">На слух (Audio → TH + RU)</div>
<div class="ear-box">
  <div class="audio-row">{{ThaiAudio}}</div>
  <div class="ear-prompt">Узнайте тайское слово/фразу, тон и смысл на слух</div>
</div>
{{/ThaiAudio}}"""

VOCAB_CARD2_AFMT = """\
<div class="card-kind">На слух (Audio → TH + RU)</div>
<div class="thai-word">{{Thai}}</div>
<div class="street-font-row">
  <span class="street-chip">Вывески / меню:</span>
  <span class="thai-loopless">{{Thai}}</span>
</div>
<div class="audio-row">{{ThaiAudio}}</div>
<div class="phonetics-box">{{Phonetics}}</div>
<hr>
<div class="ru-meaning">{{Russian}}</div>
{{#Components}}<div class="components">{{Components}}</div>{{/Components}}
{{#Visual}}<div class="visual">{{Visual}}</div>{{/Visual}}
{{#Examples}}<div class="example">{{Examples}}</div>{{/Examples}}"""

VOCAB_CARD3_QFMT = """\
{{#RecallFlag}}
<div class="card-kind">Активная речь (RU → TH)</div>
<div class="ru-meaning">{{Russian}}</div>
{{/RecallFlag}}"""

VOCAB_CARD3_AFMT = """\
<div class="card-kind">Активная речь (RU → TH)</div>
<div class="ru-meaning">{{Russian}}</div>
<hr>
<div class="thai-word">{{Thai}}</div>
<div class="street-font-row">
  <span class="street-chip">Вывески / меню:</span>
  <span class="thai-loopless">{{Thai}}</span>
</div>
{{#ThaiAudio}}<div class="audio-row">{{ThaiAudio}}</div>{{/ThaiAudio}}
<div class="phonetics-box">{{Phonetics}}</div>
{{#Components}}<div class="components">{{Components}}</div>{{/Components}}
{{#Visual}}<div class="visual">{{Visual}}</div>{{/Visual}}
{{#Examples}}<div class="example">{{Examples}}</div>{{/Examples}}"""


CARD_CSS = """\
@font-face {
    font-family: 'ThaiLooped';
    src: url('_Sarabun-Regular.ttf');
}
@font-face {
    font-family: 'ThaiLoopless';
    src: url('_Kanit-Regular.ttf');
}

.card {
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    font-size: 17px;
    text-align: left;
    padding: 22px 26px;
    background: #fafafa;
    color: #222;
    max-width: 640px;
    margin: 0 auto;
    line-height: 1.55;
}

.card-kind {
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 1.4px;
    color: #888;
    text-align: center;
    margin-bottom: 10px;
    font-weight: 600;
}

/* Primary looped book script (Tahoma / Thonburi are native OS looped Thai fonts) */
.thai-glyph {
    font-family: 'ThaiLooped', 'Noto Sans Thai Looped', 'Sarabun', 'Tahoma', 'Thonburi', sans-serif;
    font-size: 68px;
    font-weight: 600;
    text-align: center;
    color: #1a237e;
    margin: 12px 0 8px;
    line-height: 1.35;
}

.thai-word {
    font-family: 'ThaiLooped', 'Noto Sans Thai Looped', 'Sarabun', 'Tahoma', 'Thonburi', sans-serif;
    font-size: 46px;
    font-weight: 600;
    text-align: center;
    color: #1a1a1a;
    margin: 12px 0 6px;
    line-height: 1.4;
}

/* Modern loopless signage/menu font (Leelawadee UI on Win, Sukhumvit Set on macOS/iOS) */
.street-font-row {
    text-align: center;
    margin: 4px 0 10px;
    color: #607d8b;
    font-size: 13px;
}

.street-chip {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    color: #78909c;
    margin-right: 6px;
}

.thai-loopless {
    font-family: 'ThaiLoopless', 'Kanit', 'Prompt', 'Leelawadee UI', 'Sukhumvit Set', sans-serif;
    font-size: 28px;
    font-weight: 500;
    color: #37474f;
    vertical-align: middle;
}

.audio-row {
    text-align: center;
    margin: 6px 0;
}

.phonetics-box {
    text-align: center;
    margin: 8px 0 10px;
    padding: 8px 12px;
    background: #f1f5f9;
    border-radius: 8px;
    font-size: 15px;
}

/* Okabe-Ito-safe 5-tone chips */
.tone-chip {
    display: inline-block;
    padding: 2px 8px;
    margin: 2px 3px;
    border-radius: 5px;
    font-size: 13px;
    font-weight: 600;
    color: #fff;
}
.tone-mid     { background: #607D8B; }
.tone-low     { background: #1E88E5; }
.tone-falling { background: #E53935; }
.tone-high    { background: #FB8C00; }
.tone-rising  { background: #00897B; }

.class-badge {
    display: inline-block;
    padding: 2px 9px;
    border-radius: 4px;
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    margin: 2px 4px;
}
.cls-mid  { background: #E8F5E9; color: #1B5E20; border: 1px solid #81C784; }
.cls-high { background: #FFF3E0; color: #E65100; border: 1px solid #FFB74D; }
.cls-low  { background: #E3F2FD; color: #0D47A1; border: 1px solid #64B5F6; }

.r-badge {
    display: inline-block;
    padding: 2px 8px;
    margin: 4px 3px 0;
    border-radius: 4px;
    font-size: 12px;
    font-weight: 600;
    background: #FFF8E1;
    color: #B71C1C;
    border: 1px solid #FFE082;
}

.ru-meaning {
    font-size: 22px;
    font-weight: 600;
    color: #1e293b;
    text-align: center;
    margin: 10px 0;
}

.meta-line {
    font-size: 13px;
    color: #64748b;
    text-align: center;
    font-weight: normal;
    margin-top: 4px;
}

.trap-box {
    font-size: 14px;
    color: #9a3412;
    background: #fff7ed;
    border-left: 3px solid #ea580c;
    padding: 7px 11px;
    margin: 8px 0;
    border-radius: 0 6px 6px 0;
    text-align: left;
    font-weight: normal;
}

.components {
    font-size: 15px;
    color: #334155;
    margin: 8px 0;
    padding: 9px 13px;
    background: rgba(16, 185, 129, 0.07);
    border-left: 3px solid #10b981;
    border-radius: 0 6px 6px 0;
}

.mnemonic {
    font-size: 15px;
    color: #334155;
    margin: 8px 0;
    padding: 9px 13px;
    background: rgba(139, 92, 246, 0.07);
    border-left: 3px solid #8b5cf6;
    border-radius: 0 6px 6px 0;
}

.example {
    font-size: 15px;
    color: #1e293b;
    margin: 10px 0;
    padding: 10px 14px;
    background: #f0f4f8;
    border-left: 3px solid #3b82f6;
    border-radius: 0 6px 6px 0;
    line-height: 1.6;
}

.ex-item {
    margin-bottom: 10px;
}
.ex-item:last-child {
    margin-bottom: 0;
}
.ex-th {
    font-family: 'ThaiLooped', 'Noto Sans Thai Looped', 'Sarabun', 'Tahoma', 'Thonburi', sans-serif;
    font-size: 21px;
    font-weight: 600;
    color: #0f172a;
}
.ex-phon {
    font-family: 'Consolas', 'Menlo', monospace;
    font-size: 13px;
    color: #64748b;
}
.ex-ru {
    font-size: 14px;
    color: #334155;
}
.spk-chip {
    display: inline-block;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    padding: 1px 6px;
    border-radius: 3px;
    margin-right: 6px;
    font-weight: 700;
}
.spk-male   { background: #dbeafe; color: #1d4ed8; }
.spk-female { background: #fce7f3; color: #be185d; }

.ear-box {
    text-align: center;
    padding: 24px 16px;
    margin: 14px 0;
    background: #f1f5f9;
    border-radius: 12px;
    border: 1px dashed #94a3b8;
}
.ear-prompt {
    font-size: 17px;
    color: #334155;
    margin-top: 10px;
}

.grammar-prompt {
    font-size: 21px;
    font-weight: 600;
    color: #1e293b;
    text-align: center;
    padding: 18px 12px;
}
.grammar-title {
    font-size: 19px;
    font-weight: 700;
    color: #1e3a8a;
    text-align: center;
    margin-bottom: 8px;
}
.grammar-formula {
    font-family: 'Consolas', 'Segoe UI', monospace;
    font-size: 14px;
    font-weight: 600;
    text-align: center;
    padding: 8px 12px;
    background: #e0f2fe;
    color: #0369a1;
    border-radius: 6px;
    margin: 8px 0;
}
.grammar-exp {
    font-size: 15px;
    margin: 10px 0;
}

.visual {
    text-align: center;
    margin: 10px 0;
}
.visual img, .visual svg {
    max-width: 100%;
    max-height: 250px;
    height: auto;
    border-radius: 8px;
}

.replay-button, .replaybutton {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    vertical-align: middle;
    margin-left: 4px;
    text-decoration: none;
}
.replay-button svg, .replaybutton svg {
    width: 26px;
    height: 26px;
}

hr {
    border: none;
    border-top: 1px solid #e2e8f0;
    margin: 12px 0;
}

/* Dark / Night Mode */
.nightMode .card { background: #1a1b1e; color: #e2e8f0; }
.nightMode .thai-glyph { color: #93c5fd; }
.nightMode .thai-word { color: #f8fafc; }
.nightMode .thai-loopless { color: #cbd5e1; }
.nightMode .phonetics-box, .nightMode .ear-box { background: #25262b; border-color: #475569; }
.nightMode .ru-meaning, .nightMode .grammar-prompt { color: #f1f5f9; }
.nightMode .grammar-title { color: #93c5fd; }
.nightMode .grammar-formula { background: #1e293b; color: #7dd3fc; }
.nightMode .trap-box { background: #2c1a12; color: #fdba74; border-left-color: #f97316; }
.nightMode .components { background: rgba(16,185,129,0.12); color: #cbd5e1; }
.nightMode .mnemonic { background: rgba(139,92,246,0.14); color: #cbd5e1; }
.nightMode .example { background: #25262b; color: #cbd5e1; }
.nightMode .ex-th { color: #f8fafc; }
.nightMode .ear-prompt { color: #cbd5e1; }
.nightMode hr { border-top-color: #334155; }
"""
