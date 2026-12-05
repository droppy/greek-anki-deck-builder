"""Configuration constants for Russian dictionary deck."""
from pathlib import Path

DEFAULT_CARD_CACHE = "russian_dict_cache.sq3"
DEFAULT_IMAGE_DIR = "russian_dict_images"
from anki_common import DEFAULT_SONNET_MODEL as DEFAULT_MODEL
WORD_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "russian_dict" / "word_prompt.txt"

FIELDS = ["Word", "Translation", "Example", "Mnemonic", "Visual"]

# Card 1: Recognition — see Russian, recall English
CARD1_QFMT = """\
<div class="card-label">What does this mean?</div>
<div class="word">{{Word}}</div>"""

CARD1_AFMT = """\
<div class="word">{{Word}}</div>
<hr>
<div class="translation">{{Translation}}</div>
{{#Example}}
<div class="example">{{Example}}</div>
{{/Example}}
{{#Mnemonic}}
<div class="mnemonic">{{Mnemonic}}</div>
{{/Mnemonic}}
{{#Visual}}
<div class="visual">{{Visual}}</div>
{{/Visual}}"""

# Card 2: Recall — see English + picture (hidden for grammar diagrams), recall Russian
CARD2_QFMT = """\
<div class="card-label">How do you say this in Russian?</div>
<div class="translation">{{Translation}}</div>
{{#Visual}}
<div class="visual recall-visual">{{Visual}}</div>
{{/Visual}}"""

CARD2_AFMT = """\
<div class="translation">{{Translation}}</div>
<hr>
<div class="word">{{Word}}</div>
{{#Example}}
<div class="example">{{Example}}</div>
{{/Example}}
{{#Mnemonic}}
<div class="mnemonic">{{Mnemonic}}</div>
{{/Mnemonic}}
{{#Visual}}
<div class="visual">{{Visual}}</div>
{{/Visual}}"""

CARD_CSS = """\
.card {
    font-family: 'Comic Sans MS', 'Chalkboard SE', 'Comic Neue', cursive, sans-serif;
    text-align: center;
    padding: 20px;
    min-height: 250px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
}
.word {
    font-size: clamp(24px, 6vw, 48px);
    font-weight: bold;
    color: #2c3e50;
    margin: 15px 0;
    line-height: 1.25;
}
.word-long {
    font-size: clamp(20px, 4.5vw, 32px);
}
.translation {
    font-size: 28px;
    color: #27ae60;
    margin: 10px 0;
}
.example {
    font-size: 20px;
    color: #2980b9;
    margin: 10px 0;
    line-height: 1.5;
    padding: 8px;
    background: rgba(41, 128, 185, 0.08);
    border-radius: 8px;
}
.mnemonic {
    font-size: 18px;
    color: #8e44ad;
    margin: 10px 0;
    padding: 8px;
    background: rgba(142, 68, 173, 0.08);
    border-radius: 8px;
}
.visual {
    margin: 12px auto;
    max-width: 250px;
}
.visual img {
    max-width: 100%;
    border-radius: 10px;
}
/* Grammar SVG diagrams contain the Russian rules/endings, so hide them on the Recall front */
.recall-visual .grammar-visual {
    display: none;
}
hr {
    border: none;
    border-top: 2px dashed #bdc3c7;
    margin: 12px 0;
}
.card-label {
    font-size: 14px;
    color: #95a5a6;
    font-style: italic;
    margin-bottom: 5px;
}
/* Kid-friendly larger audio play button (Anki Desktop, AnkiMobile, AnkiDroid) */
.replay-button, .replaybutton {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    vertical-align: middle;
    margin-left: 8px;
}
.replay-button svg, .replaybutton svg {
    width: 44px;
    height: 44px;
}
/* Dark mode support */
.nightMode .card, .night_mode .card {
    background: linear-gradient(135deg, #1e2430 0%, #2b3344 100%);
    color: #ecf0f1;
}
.nightMode .word, .night_mode .word { color: #f8f9fa; }
.nightMode .translation, .night_mode .translation { color: #58d68d; }
.nightMode .example, .night_mode .example {
    color: #85c1e9;
    background: rgba(133, 193, 233, 0.12);
}
.nightMode .mnemonic, .night_mode .mnemonic {
    color: #d7bde2;
    background: rgba(215, 189, 226, 0.12);
}
.nightMode .card-label, .night_mode .card-label { color: #95a5a6; }
@media (prefers-color-scheme: dark) {
    .card { background: linear-gradient(135deg, #1e2430 0%, #2b3344 100%); color: #ecf0f1; }
    .word { color: #f8f9fa; }
    .translation { color: #58d68d; }
    .example { color: #85c1e9; background: rgba(133, 193, 233, 0.12); }
    .mnemonic { color: #d7bde2; background: rgba(215, 189, 226, 0.12); }
}"""
