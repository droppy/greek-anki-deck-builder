"""Euro money cards: count coins & notes, shopping totals, and change.

Implements the "eur_count" / "eur_total" / "eur_change" level kinds. Amounts are
integer cents throughout. Counting cards carry a deterministic SVG of real-looking
euro coins and notes (true relative sizes and colours, so 10c is smaller than 5c
just like in a wallet); totals and change cards are text with emoji. Each level is
built in stages (cents -> whole euros -> mixed, 50c steps before 10c steps) and each
stage is downsampled evenly, so the order runs easy -> hard.
"""
import html
import itertools
from dataclasses import dataclass
from typing import List, Optional

from .problems import _downsample


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------
def euro_label(cents: int) -> str:
    """45 -> '45c', 290 -> '€2.90', 1700 -> '€17'."""
    if cents < 100:
        return f"{cents}c"
    if cents % 100 == 0:
        return f"€{cents // 100}"
    return f"€{cents // 100}.{cents % 100:02d}"


_NOTES = (2000, 1000, 500)
_COINS = (200, 100, 50, 20, 10, 5, 2, 1)
_WORDS = {1: "one", 2: "two", 3: "three", 4: "four"}


def _piece_name(denom: int) -> str:
    return f"{euro_label(denom)} {'note' if denom in _NOTES else 'coin'}"


def _pieces_words(counts: dict) -> str:
    """{200: 1, 20: 2} -> 'one €2 coin, two 20c coins' (biggest first)."""
    parts = []
    for d in _NOTES + _COINS:
        k = counts.get(d, 0)
        if k:
            parts.append(f"{_WORDS[k]} {_piece_name(d)}{'s' if k > 1 else ''}")
    return ", ".join(parts)


# ---------------------------------------------------------------------------
# Problem
# ---------------------------------------------------------------------------
@dataclass
class EuroProblem:
    """A euro money card. ``svg``/``image_key`` are set only for counting cards."""

    kind: str          # "eur_count" | "eur_total" | "eur_change"
    key: str           # unique cache/GUID key, "eur:"-prefixed
    body_html: str     # what the card front shows above the question
    question: str
    answer_cents: int
    prompt_text: str   # verbal description sent to Claude (unique per problem)
    level: int = 0
    position: int = 0
    op: str = "money"
    svg: Optional[str] = None
    image_key: Optional[str] = None

    @property
    def answer_label(self) -> str:
        return euro_label(self.answer_cents)

    @property
    def display(self) -> str:
        return f"{self.question}  ({self.prompt_text})"

    @property
    def answer_html(self) -> str:
        return (
            '<span style="color:#27ae60;font-weight:bold">'
            f"{html.escape(self.answer_label)}</span>"
        )

    @property
    def problem_html(self) -> str:
        return f'{self.body_html}<div class="question">{html.escape(self.question)}</div>'


# ---------------------------------------------------------------------------
# SVG: euro coins and notes
# ---------------------------------------------------------------------------
_COPPER = ("#c8794a", "#8e4f2b")
_GOLD = ("#e2bc4b", "#a8862a")
_SILVER = ("#d5d8dc", "#8f969c")
# cents -> (diameter mm, outer (fill, stroke), inner fill or None)
_COIN_SPEC = {
    1: (16.25, _COPPER, None),
    2: (18.75, _COPPER, None),
    5: (21.25, _COPPER, None),
    10: (19.75, _GOLD, None),
    20: (22.25, _GOLD, None),
    50: (24.25, _GOLD, None),
    100: (23.25, _GOLD, _SILVER[0]),   # €1: gold ring, silver centre
    200: (25.75, _SILVER, _GOLD[0]),   # €2: silver ring, gold centre
}
# cents -> (width mm, height mm, colour) for the current Europa-series notes
_NOTE_SPEC = {
    500: (120, 62, "#9aa3a6"),
    1000: (127, 67, "#d9534f"),
    2000: (133, 72, "#4a7fc1"),
}
_PX_PER_MM_COIN = 3.1
_PX_PER_MM_NOTE = 1.25


def _coin_svg(cx: float, cy: float, denom: int) -> str:
    dia, (fill, stroke), inner = _COIN_SPEC[denom]
    r = dia * _PX_PER_MM_COIN / 2
    out = [
        f"<circle cx='{cx:.1f}' cy='{cy:.1f}' r='{r:.1f}' fill='{fill}' "
        f"stroke='{stroke}' stroke-width='3'/>"
    ]
    if inner:
        out.append(
            f"<circle cx='{cx:.1f}' cy='{cy:.1f}' r='{r * 0.7:.1f}' fill='{inner}' "
            f"stroke='{stroke}' stroke-width='1.5'/>"
        )
    number = str(denom // 100) if denom >= 100 else str(denom)
    unit = "EURO" if denom >= 100 else "CENT"
    out.append(
        f"<text x='{cx:.1f}' y='{cy + 6:.1f}' text-anchor='middle' font-size='{r * 0.8:.0f}' "
        f"font-weight='bold' fill='#3b2a14' font-family='Arial'>{number}</text>"
        f"<text x='{cx:.1f}' y='{cy + r * 0.62:.1f}' text-anchor='middle' "
        f"font-size='{max(7, r * 0.26):.0f}' fill='#3b2a14' font-family='Arial'>{unit}</text>"
    )
    return "".join(out)


def _note_svg(x: float, y: float, denom: int) -> str:
    w_mm, h_mm, colour = _NOTE_SPEC[denom]
    w, h = w_mm * _PX_PER_MM_NOTE, h_mm * _PX_PER_MM_NOTE
    n = denom // 100
    return (
        f"<rect x='{x:.1f}' y='{y:.1f}' width='{w:.1f}' height='{h:.1f}' rx='6' "
        f"fill='{colour}' stroke='#2c3e50' stroke-width='2'/>"
        f"<rect x='{x + 6:.1f}' y='{y + 6:.1f}' width='{w - 12:.1f}' height='{h - 12:.1f}' rx='4' "
        f"fill='none' stroke='#ffffff' stroke-opacity='0.55' stroke-width='1.5'/>"
        f"<text x='{x + 14:.1f}' y='{y + h * 0.62:.1f}' font-size='{h * 0.5:.0f}' "
        f"font-weight='bold' fill='#ffffff' font-family='Arial'>{n}</text>"
        f"<text x='{x + w - 12:.1f}' y='{y + h - 12:.1f}' text-anchor='end' font-size='14' "
        f"font-weight='bold' fill='#ffffff' font-family='Arial'>EURO</text>"
    )


def euro_svg(counts: dict) -> str:
    """Draw notes (top, two per row) and coins (below, four per row), biggest first."""
    notes = [d for d in _NOTES for _ in range(counts.get(d, 0))]
    coins = [d for d in _COINS for _ in range(counts.get(d, 0))]
    width, gap = 360, 10
    parts, y = [], gap
    for i in range(0, len(notes), 2):
        row = notes[i:i + 2]
        x, row_h = gap, 0
        for d in row:
            parts.append(_note_svg(x, y, d))
            x += _NOTE_SPEC[d][0] * _PX_PER_MM_NOTE + gap
            row_h = max(row_h, _NOTE_SPEC[d][1] * _PX_PER_MM_NOTE)
        y += row_h + gap
    cell = 88
    for i in range(0, len(coins), 4):
        for j, d in enumerate(coins[i:i + 4]):
            parts.append(_coin_svg(j * cell + cell / 2 + 4, y + cell / 2, d))
        y += cell
    return (
        f"<svg viewBox='0 0 {width} {y + gap:.0f}' xmlns='http://www.w3.org/2000/svg'>"
        + "".join(parts) + "</svg>"
    )


# ---------------------------------------------------------------------------
# Counting coins & notes
# ---------------------------------------------------------------------------
def _combos(denoms, max_each, min_items, max_items, max_total, require=()):
    """All {denom: count} with the given limits; ``require`` = groups needing >=1 piece."""
    out = []
    for ks in itertools.product(range(max_each + 1), repeat=len(denoms)):
        counts = {d: k for d, k in zip(denoms, ks) if k}
        items = sum(ks)
        total = sum(d * k for d, k in counts.items())
        if not (min_items <= items <= max_items) or total > max_total:
            continue
        if any(not any(counts.get(d) for d in group) for group in require):
            continue
        out.append((total, items, counts))
    out.sort(key=lambda t: (t[0], t[1]))
    return out


def _gen_count(per_stage: int) -> List[EuroProblem]:
    stages = [
        # cents only, under €1
        _combos((50, 20, 10, 5, 2, 1), 2, 2, 4, 99),
        # whole euros: €1/€2 coins and €5/€10/€20 notes
        _combos((2000, 1000, 500, 200, 100), 2, 2, 4, 5000),
        # euros and cents together
        _combos((500, 200, 100, 50, 20, 10), 2, 2, 5, 1000,
                require=((500, 200, 100), (50, 20, 10))),
    ]
    problems = []
    for stage in stages:
        for total, _items, counts in _downsample(stage, per_stage):
            sig = "-".join(f"{d}x{k}" for d, k in sorted(counts.items(), reverse=True))
            problems.append(EuroProblem(
                kind="eur_count",
                key=f"eur:count:{sig}",
                body_html=f'<img class="math-img" src="eur_{sig.replace("-", "_")}.png">',
                question="How much money is this?",
                answer_cents=total,
                prompt_text=_pieces_words(counts),
                svg=euro_svg(counts),
                image_key=f"eur_{sig.replace('-', '_')}",
            ))
    return problems


# ---------------------------------------------------------------------------
# Shopping totals and change
# ---------------------------------------------------------------------------
# (name, emoji, price in cents). Everyday prices a child meets in a shop.
SHOP_ITEMS = (
    ("banana", "🍌", 30),
    ("apple", "🍎", 50),
    ("cookie", "🍪", 50),
    ("pencil", "✏️", 60),
    ("water", "💧", 70),
    ("lollipop", "🍭", 80),
    ("balloon", "🎈", 90),
    ("stickers", "🌟", 100),
    ("milk", "🥛", 110),
    ("croissant", "🥐", 120),
    ("juice", "🧃", 150),
    ("chocolate bar", "🍫", 170),
    ("bread", "🍞", 200),
    ("notebook", "📒", 230),
    ("ice cream", "🍦", 250),
    ("comic", "📖", 300),
    ("crayons", "🖍️", 390),
    ("toy car", "🚗", 400),
    ("yo-yo", "🪀", 500),
    ("ball", "⚽", 800),
)

_SHOP_STYLE = "font-size:24px;line-height:1.8;margin:6px 0"


def _item_line(name: str, emoji: str, price: int) -> str:
    return f"{emoji} {html.escape(name)} <b>{euro_label(price)}</b>"


def _price_stage(*prices: int) -> int:
    """0 whole euros, 1 50c steps, 2 10c steps without carrying, 3 with carrying."""
    if all(p % 100 == 0 for p in prices):
        return 0
    if all(p % 50 == 0 for p in prices):
        return 1
    return 2 if sum(p % 100 for p in prices) < 100 else 3


def _gen_total(per_stage: int, max_total: int) -> List[EuroProblem]:
    stages = [[], [], [], []]
    for (n1, e1, p1), (n2, e2, p2) in itertools.combinations(SHOP_ITEMS, 2):
        if p1 + p2 <= max_total:
            stages[_price_stage(p1, p2)].append((p1 + p2, n1, e1, p1, n2, e2, p2))
    problems = []
    for stage in stages:
        stage.sort()
        for total, n1, e1, p1, n2, e2, p2 in _downsample(stage, per_stage):
            problems.append(EuroProblem(
                kind="eur_total",
                # no spaces: the cache strips them from keys ("ice cream" -> "icecream")
                key=f"eur:total:{n1.replace(' ', '')}{p1}+{n2.replace(' ', '')}{p2}",
                body_html=(
                    f'<div style="{_SHOP_STYLE}">{_item_line(n1, e1, p1)}<br>'
                    f"{_item_line(n2, e2, p2)}</div>"
                ),
                question="How much do they cost together?",
                answer_cents=total,
                prompt_text=f"{n1} {euro_label(p1)} + {n2} {euro_label(p2)}",
            ))
    return problems


_PAY_WITH = (100, 200, 500, 1000)


def _gen_change(per_stage: int) -> List[EuroProblem]:
    stages = [[], [], [], []]
    for name, emoji, price in SHOP_ITEMS:
        # Pay with the smallest coin/note that covers the price, and with the next one up.
        options = [d for d in _PAY_WITH if d > price][:2]
        for paid in options:
            change = paid - price
            stage = 0 if price % 100 == 0 else 1 if price < 100 else 2 if price % 50 == 0 else 3
            stages[stage].append((change, name, emoji, price, paid))
    problems = []
    for stage in stages:
        stage.sort()
        for change, name, emoji, price, paid in _downsample(stage, per_stage):
            problems.append(EuroProblem(
                kind="eur_change",
                key=f"eur:change:{name.replace(' ', '')}{price}/{paid}",
                body_html=(
                    f'<div style="{_SHOP_STYLE}">{_item_line(name, emoji, price)}<br>'
                    f"You pay with a <b>{_piece_name(paid)}</b></div>"
                ),
                question="How much change do you get?",
                answer_cents=change,
                prompt_text=(
                    f"{name} {'cost' if name.endswith('s') else 'costs'} {euro_label(price)}, "
                    f"paid with a {_piece_name(paid)}"
                ),
            ))
    return problems


def generate_euro_problems(level_def: dict) -> List[EuroProblem]:
    """Build ordered euro problems for an eur_count / eur_total / eur_change level."""
    kind = level_def["kind"]
    per_stage = level_def.get("per_stage", 8)
    if kind == "eur_count":
        return _gen_count(per_stage)
    if kind == "eur_total":
        return _gen_total(per_stage, level_def.get("max_total", 1000))
    if kind == "eur_change":
        return _gen_change(per_stage)
    raise ValueError(f"Unknown euro kind {kind!r}")
