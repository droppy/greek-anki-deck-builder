"""Configuration constants and defaults for math deck."""
from pathlib import Path

# Default file names
DEFAULT_CARD_CACHE = "math_card_cache.sq3"
DEFAULT_IMAGE_DIR = "math_images"

# Claude API
from anki_common import DEFAULT_SONNET_MODEL as DEFAULT_MODEL
_PROMPT_DIR = Path(__file__).parent.parent / "prompts" / "math"
HINT_PROMPT_PATH = _PROMPT_DIR / "hint_prompt.txt"
FRACTION_HINT_PROMPT_PATH = _PROMPT_DIR / "fraction_hint_prompt.txt"
VISUAL_HINT_PROMPT_PATH = _PROMPT_DIR / "visual_hint_prompt.txt"
EURO_HINT_PROMPT_PATH = _PROMPT_DIR / "euro_hint_prompt.txt"
ORDER_PROMPT_PATH = _PROMPT_DIR / "order_prompt.txt"

# Anki field names in order
FIELDS = ["Problem", "Answer", "Hint", "FunFact"]

# Operation colors (inline style in Problem field).
# Drawn from the Okabe-Ito colour-blind-safe palette so the +/- pair (the most
# common red/green confusion) and all four arithmetic ops stay distinguishable
# under deuteranopia/protanopia. The operation SYMBOL is always shown as well,
# so colour is only a secondary cue, never the sole signal.
OP_COLORS = {
    "+": "#009E73",        # bluish-green (add)
    "-": "#D55E00",        # vermillion (subtract) — CVD-distinct from add
    "*": "#0072B2",        # blue (multiply)
    "/": "#CC79A7",        # reddish-purple (divide)
    "cmp": "#16a085",      # teal (comparison <, >, =) — appears alone, no clash
    "simplify": "#8e44ad", # purple (fraction simplification) — appears alone
}

# Display symbols for operations
OP_SYMBOLS = {
    "+": "+",
    "-": "\u2212",   # minus sign
    "*": "\u00d7",   # multiplication sign
    "/": "\u00f7",   # division sign
    "cmp": "?",      # comparison placeholder
}

# Card templates.
#
# Two variants of the front/back share one note type (same model id, same
# fields, same single template name) so switching between them on re-import is a
# pure template-HTML change that PRESERVES Anki scheduling/progress:
#   - standard:  bare problem on the front (the hint is NOT shown until the back,
#                so the child must attempt retrieval first — the testing effect)
#   - type-in:   adds a {{type:Answer}} box so the child types the answer and gets
#                immediate, objective feedback (auto-enabled for number-only decks)
#
# The hint deliberately lives on the BACK only: a hint on the front invites
# peeking before retrieval, which converts an effortful test into passive reading.

# --- Standard front (question side): problem only, attempt-first ---
CARD_QFMT = """\
<div class="problem">{{Problem}}</div>"""

# --- Standard back (answer side) ---
CARD_AFMT = """\
<div class="problem">{{Problem}}</div>
<div class="answer">{{Answer}}</div>
<hr>
<div class="hint">{{Hint}}</div>
{{#FunFact}}
<div class="funfact">\U0001f389 {{FunFact}}</div>
{{/FunFact}}"""

# --- Type-in front: problem + a type-the-answer box ---
CARD_QFMT_TYPEIN = """\
<div class="problem">{{Problem}}</div>
<div class="type-in">{{type:Answer}}</div>"""

# --- Type-in back: show the typed-vs-correct comparison, then the hint ---
CARD_AFMT_TYPEIN = """\
<div class="problem">{{Problem}}</div>
<hr>
<div class="typed">{{type:Answer}}</div>
<div class="hint">{{Hint}}</div>
{{#FunFact}}
<div class="funfact">\U0001f389 {{FunFact}}</div>
{{/FunFact}}"""

# Kid-friendly CSS
CARD_CSS = """\
.card {
    font-family: 'Comic Sans MS', 'Chalkboard SE', 'Comic Neue', cursive, sans-serif;
    text-align: center;
    background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
    padding: 20px;
    min-height: 200px;
    display: flex;
    flex-direction: column;
    justify-content: center;
}
.problem {
    font-size: 42px;
    font-weight: bold;
    margin: 20px 0;
    color: #2c3e50;
}
.answer {
    font-size: 56px;
    font-weight: bold;
    color: #27ae60;
    margin: 15px 0;
}
.hint {
    font-size: 24px;
    margin: 15px 0;
    line-height: 1.6;
}
/* Type-in answer box (front) — big and finger-friendly for small hands */
.type-in {
    margin: 18px 0;
}
#typeans {
    font-size: 34px;
    text-align: center;
    padding: 6px 12px;
    border: 3px solid #0072B2;
    border-radius: 12px;
    font-family: 'Comic Sans MS', 'Comic Neue', cursive, sans-serif;
}
/* Typed-vs-correct comparison (back) */
.typed {
    font-size: 40px;
    font-weight: bold;
    margin: 15px 0;
}
.funfact {
    font-size: 18px;
    color: #8e44ad;
    margin-top: 15px;
    padding: 10px;
    background: rgba(255, 255, 255, 0.6);
    border-radius: 10px;
}
hr {
    border: none;
    border-top: 2px dashed #bdc3c7;
    margin: 15px 0;
}
/* Stacked fractions: <span class="frac"><span class="num">1</span><span class="slash">/</span><span class="den">2</span></span>
   The slash is for CSS-less views (Anki editor, Browse list) and is hidden on the card. */
.frac {
    display: inline-block;
    vertical-align: middle;
    text-align: center;
    margin: 0 4px;
    line-height: 1.05;
}
.frac .num {
    display: block;
    border-bottom: 3px solid currentColor;
    padding: 0 6px;
}
.frac .den {
    display: block;
    padding: 0 6px;
}
.frac .slash {
    display: none;
}
/* Visual cards (clock / shape / money) */
.math-img {
    max-width: 280px;
    max-height: 280px;
    margin: 10px auto;
    display: block;
}
.question {
    font-size: 26px;
    color: #2c3e50;
    margin-top: 6px;
}
/* Dark mode support (Anki Desktop/Mobile .nightMode + system preference) */
.nightMode .card, .night_mode .card {
    background: linear-gradient(135deg, #1e2430 0%, #2b3344 100%);
    color: #ecf0f1;
}
.nightMode .problem, .night_mode .problem,
.nightMode .question, .night_mode .question {
    color: #ecf0f1;
}
.nightMode .answer, .night_mode .answer {
    color: #58d68d;
}
.nightMode .funfact, .night_mode .funfact {
    color: #d2b4de;
    background: rgba(255, 255, 255, 0.08);
}
.nightMode #typeans, .night_mode #typeans {
    background: #1b212c;
    color: #ecf0f1;
    border-color: #5dade2;
}
@media (prefers-color-scheme: dark) {
    .card {
        background: linear-gradient(135deg, #1e2430 0%, #2b3344 100%);
        color: #ecf0f1;
    }
    .problem, .question { color: #ecf0f1; }
    .answer { color: #58d68d; }
    .funfact { color: #d2b4de; background: rgba(255, 255, 255, 0.08); }
    #typeans { background: #1b212c; color: #ecf0f1; border-color: #5dade2; }
}"""

# Level definitions. Levels are ordered by difficulty for a grade 1-3 child.
#
# Common keys:  name, description, kind, grade
# Per-kind keys:
#   any kind  -> optional keep (fixed random subset of the level's cards; lower it
#                to shrink a level -- lowering count instead swaps in cards Anki
#                hasn't seen)
#   int       -> ops, a_range, b_range  (or pairs); optional max_result, count,
#                keep_order (True = cards in the order listed, not difficulty-sorted)
#   missing   -> ops, a_range, b_range; optional max_result, count
#   compare   -> a_range, deltas, step; optional count
#   fraction  -> frac_op, denom_range, like, simplify_answer, ...  (see fraction_problems.py)
#   time/shape/money -> see visual_problems.py
#   eur_count/eur_total/eur_change -> per_stage; eur_total also max_total (see euro_problems.py)
#
# NOTE: the card cache is keyed by (problem_key, age) and Anki GUIDs by
# problem_key, both independent of the level NUMBER -- so this renumbering does
# not invalidate cached hints or change card identity.
LEVELS = {
    # ---- Integer foundation (grade 1) ----
    1: {
        "name": "Add within 10",
        "description": "Single-digit addition (0-9 + 0-9)",
        "kind": "int", "grade": "1",
        "ops": ["+"], "a_range": (0, 9), "b_range": (0, 9),
    },
    2: {
        "name": "Subtract within 10",
        "description": "Single-digit subtraction (result \u2265 0)",
        "kind": "int", "grade": "1",
        "ops": ["-"], "a_range": (0, 9), "b_range": (0, 9),
    },
    3: {
        "name": "Mixed +/\u2212 within 10",
        "description": "Single-digit addition and subtraction mixed",
        "kind": "int", "grade": "1",
        "ops": ["+", "-"], "a_range": (0, 9), "b_range": (0, 9),
    },
    4: {
        "name": "Missing number to 10",
        "description": "Find the missing addend, e.g. 3 + ? = 7",
        "kind": "missing", "grade": "1",
        "ops": ["+"], "a_range": (1, 9), "b_range": (1, 9), "max_result": 10,
    },
    # ---- Within 20 / place value (grade 1-2) ----
    5: {
        "name": "Add within 20",
        "description": "Two-digit + single-digit (10-19 + 1-9)",
        "kind": "int", "grade": "1-2",
        "ops": ["+"], "a_range": (10, 19), "b_range": (1, 9),
    },
    6: {
        "name": "Subtract within 20",
        "description": "Two-digit \u2212 single-digit (10-19 \u2212 1-9)",
        "kind": "int", "grade": "1-2",
        "ops": ["-"], "a_range": (10, 19), "b_range": (1, 9),
    },
    7: {
        "name": "Compare numbers",
        "description": "Greater / less / equal up to 100 (45 ? 54)",
        "kind": "compare", "grade": "1-2",
        "a_range": (1, 100), "deltas": [0, 1, 3, 12, 30], "step": 9,
    },
    # ---- Within 100 (grade 2) ----
    8: {
        "name": "Add within 100",
        "description": "Two-digit + two-digit, sums up to 99 (sampled)",
        "kind": "int", "grade": "2",
        "ops": ["+"], "a_range": (11, 88), "b_range": (11, 88),
        "max_result": 99, "count": 110, "keep": 30,
    },
    9: {
        "name": "Subtract within 100",
        "description": "Two-digit \u2212 two-digit (sampled)",
        "kind": "int", "grade": "2",
        "ops": ["-"], "a_range": (20, 99), "b_range": (10, 79), "count": 110,
        "keep": 30,
    },
    # ---- Multiplication & division (grade 2-3) ----
    10: {
        "name": "Basic multiplication",
        "description": "Multiplication 1\u20135 \u00d7 1\u20135, plus 6\u00d76 and 7\u00d77",
        "kind": "int", "grade": "2-3",
        "ops": ["*"],
        # Easier starter set; bigger products are deferred to level 11.
        "pairs": (
            [(a, b) for a in range(1, 6) for b in range(a, 6)]
            + [(6, 6), (7, 7)]
        ),
    },
    11: {
        "name": "Multiplication tables (full)",
        "description": "Full single-digit multiplication (1\u20139 \u00d7 1\u20139)",
        "kind": "int", "grade": "3",
        "ops": ["*"], "a_range": (1, 9), "b_range": (1, 9),
    },
    12: {
        "name": "Exact division",
        "description": "Division with whole-number results (divisor 1-9)",
        "kind": "int", "grade": "3",
        "ops": ["/"], "a_range": (1, 9), "b_range": (1, 9),
    },
    13: {
        "name": "Missing factor",
        "description": "Find the missing factor, e.g. ? \u00d7 4 = 12",
        "kind": "missing", "grade": "3",
        "ops": ["*"], "a_range": (2, 9), "b_range": (2, 9), "count": 90,
    },
    14: {
        "name": "Mixed all operations",
        "description": "All four operations with single and two-digit numbers",
        "kind": "int", "grade": "3",
        "ops": ["+", "-", "*", "/"], "a_range": (0, 19), "b_range": (1, 9),
    },
    # ---- Fractions (grade 3+) ----
    # "Keep the denominator" policy: like-denominator add/sub answers are NOT
    # auto-reduced (simplify_answer=False), so add/sub (15-16) come before the
    # dedicated simplify levels (17-18). Small/big ranges are disjoint so a deck
    # built from both does not create duplicate cards.
    15: {
        "name": "Fractions: add & subtract (small)",
        "description": "Like denominators 2-6, e.g. 1/4 + 1/4 = 2/4",
        "kind": "fraction", "grade": "3",
        "frac_op": "addsub", "like": True, "simplify_answer": False,
        "denom_range": (2, 6),
    },
    16: {
        "name": "Fractions: add & subtract (big)",
        "description": "Like denominators 7-12, e.g. 3/8 + 2/8 = 5/8",
        "kind": "fraction", "grade": "3",
        "frac_op": "addsub", "like": True, "simplify_answer": False,
        "denom_range": (7, 12), "count": 120,
    },
    17: {
        "name": "Fractions: simplify (small)",
        "description": "Reduce to lowest terms, e.g. 3/6 = 1/2 (denom 2-5)",
        "kind": "fraction", "grade": "3",
        "frac_op": "simplify", "reduced_denom_range": (2, 5), "max_multiplier": 3,
    },
    18: {
        "name": "Fractions: simplify (big)",
        "description": "Reduce to lowest terms (reduced denom 6-9)",
        "kind": "fraction", "grade": "3",
        "frac_op": "simplify", "reduced_denom_range": (6, 9), "max_multiplier": 4,
        "count": 120,
    },
    19: {
        "name": "Fractions: multiply (small)",
        "description": "Multiply fractions (denom 2-4) and fraction × whole",
        "kind": "fraction", "grade": "3",
        "frac_op": "mul", "denom_range": (2, 4), "include_whole": True, "whole_max": 4,
    },
    20: {
        "name": "Fractions: multiply (big)",
        "description": "Multiply fractions, bigger denominators 5-8",
        "kind": "fraction", "grade": "3",
        "frac_op": "mul", "denom_range": (5, 8), "include_whole": False, "count": 120,
    },
    21: {
        "name": "Fractions: add & subtract, unlike denominators",
        "description": "Common-denominator add/sub, answers reduced (advanced)",
        "kind": "fraction", "grade": "3-4",
        "frac_op": "addsub", "like": False, "simplify_answer": True,
        "denom_range": (2, 5), "count": 100,
    },
    # ---- Visual cards (grades 1-3): image lives in the Problem field; the
    # deck builder renders each SVG to PNG via the russian_abc Playwright
    # renderer and embeds it as Anki media. ----
    22: {
        "name": "Telling time",
        "description": "Read a clock face (o'clock → half → quarter → 5-minute)",
        "kind": "time", "grade": "1-3",
        "granularity_minutes": 5, "count": 72,
    },
    23: {
        "name": "2D shapes",
        "description": "Name the shape and count its sides",
        "kind": "shape", "grade": "1-2",
    },
    24: {
        "name": "Money",
        "description": "Count coins to find the total amount",
        "kind": "money", "grade": "2-3",
        "max_cents": 100, "max_coins": 6, "count": 48,
    },
    # ---- Appended here rather than next to L10/L12: inserting it would shift
    # every later level number, and math.bat names levels by number. ----
    25: {
        "name": "Division for grade 2",
        "description": "÷1 and n÷n, halving (÷2), then ÷3–÷5 with answers up to 5",
        "kind": "int", "grade": "2",
        "ops": ["/"],
        # Only the reverse of facts the child can already multiply (L10), in
        # three steps. Pairs are (dividend, divisor); keys match L12's, so
        # adding L12 later brings in only the remaining facts.
        "pairs": (
            [p for n in range(1, 10) for p in ((n, 1), (n, n))]       # rules: n÷1, n÷n
            + [(2 * q, 2) for q in range(2, 10)]                       # halving, to 18÷2
            + [(d * q, d) for q in range(2, 6) for d in (3, 4, 5)]     # ÷3–÷5, answers to 5
        ),
        "keep_order": True,
    },
    # ---- Euro money (grade 2). Appended like L25 so level numbers in math.bat
    # stay put. L24 counts US coins (the US grade-2 standard); these replace it
    # for kids who use euros. Each level runs in stages, easy -> hard. ----
    26: {
        "name": "Euro: count coins & notes",
        "description": "Coins 1c–€2 and €5–€20 notes: cents, then euros, then both",
        "kind": "eur_count", "grade": "2", "per_stage": 14,
    },
    27: {
        "name": "Euro: shopping totals",
        "description": "Add two prices up to €10: whole euros, 50c steps, then 10c steps",
        "kind": "eur_total", "grade": "2", "per_stage": 8, "max_total": 1000,
    },
    28: {
        "name": "Euro: change",
        "description": "Pay with a coin or note: how much change? (count up from the price)",
        "kind": "eur_change", "grade": "2", "per_stage": 8,
    },
}
