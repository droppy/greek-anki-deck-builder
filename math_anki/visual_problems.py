"""Visual math cards: telling time, 2D shapes, and money.

Implements the "time" / "shape" / "money" level kinds. Each problem carries a
deterministic SVG (rendered to PNG at build time by deck_builder via the
russian_abc Playwright renderer) plus a verbal ``prompt_text`` so Claude can
write a hint without seeing the image. No API is used to build the SVGs.
"""
import html
import math
from dataclasses import dataclass
from typing import List

from .problems import _downsample


# ---------------------------------------------------------------------------
# VisualProblem
# ---------------------------------------------------------------------------
@dataclass
class VisualProblem:
    """A visual card: an image (SVG) + a question + a plain-text answer."""

    kind: str          # "time" | "shape" | "money"
    key: str           # unique cache/GUID key
    image_key: str     # filesystem-safe PNG stem (matches <img src>)
    svg: str           # deterministic SVG markup
    question: str      # shown under the image
    answer_label: str  # plain-text answer (e.g. "3:45", "hexagon", "42¢")
    prompt_text: str   # verbal description sent to Claude
    level: int
    position: int = 0
    op: str = "visual"

    @property
    def display(self) -> str:
        return f"{self.question}  ({self.prompt_text})"

    @property
    def answer_html(self) -> str:
        return html.escape(self.answer_label)

    @property
    def problem_html(self) -> str:
        return (
            f'<img class="math-img" src="{self.image_key}.png">'
            f'<div class="question">{html.escape(self.question)}</div>'
        )


# ---------------------------------------------------------------------------
# SVG builders (deterministic, no API)
# ---------------------------------------------------------------------------
def _polar(cx: float, cy: float, length: float, angle_deg: float):
    """Point at `length` from (cx,cy), angle measured clockwise from 12 o'clock."""
    rad = math.radians(angle_deg)
    return cx + length * math.sin(rad), cy - length * math.cos(rad)


def clock_svg(h: int, m: int) -> str:
    """Analog clock face showing h:m."""
    cx = cy = 100
    r = 92
    p = [
        "<svg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'>",
        f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='#FFFDF5' "
        "stroke='#2c3e50' stroke-width='5'/>",
    ]
    # 60 subtle minute ticks (skipped on 5-minute positions where hour ticks sit)
    for m_tick in range(60):
        if m_tick % 5 == 0:
            continue
        ang = m_tick * 6
        x1, y1 = _polar(cx, cy, r - 4, ang)
        x2, y2 = _polar(cx, cy, r - 9, ang)
        p.append(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
            "stroke='#95a5a6' stroke-width='1.5'/>"
        )
    for i in range(1, 13):
        ang = i * 30
        x1, y1 = _polar(cx, cy, r - 4, ang)
        x2, y2 = _polar(cx, cy, r - 15, ang)
        p.append(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
            "stroke='#2c3e50' stroke-width='3'/>"
        )
        nx, ny = _polar(cx, cy, r - 32, ang)
        p.append(
            f"<text x='{nx:.1f}' y='{ny + 7:.1f}' text-anchor='middle' "
            "font-size='20' font-weight='bold' fill='#2c3e50' "
            f"font-family='Arial'>{i}</text>"
        )
    # hour hand (short, blue) + minute hand (long, red)
    hx, hy = _polar(cx, cy, 46, (h % 12) * 30 + m * 0.5)
    p.append(
        f"<line x1='{cx}' y1='{cy}' x2='{hx:.1f}' y2='{hy:.1f}' "
        "stroke='#2980b9' stroke-width='7' stroke-linecap='round'/>"
    )
    mx, my = _polar(cx, cy, 74, m * 6)
    p.append(
        f"<line x1='{cx}' y1='{cy}' x2='{mx:.1f}' y2='{my:.1f}' "
        "stroke='#e74c3c' stroke-width='5' stroke-linecap='round'/>"
    )
    p.append(f"<circle cx='{cx}' cy='{cy}' r='6' fill='#2c3e50'/>")
    p.append("</svg>")
    return "".join(p)


SHAPE_SIDES = {
    "triangle": 3,
    "square": 4,
    "rectangle": 4,
    "pentagon": 5,
    "hexagon": 6,
    "heptagon": 7,
    "octagon": 8,
    "circle": 0,
}


def _regular_polygon_points(cx, cy, r, n, rotation_deg=-90) -> str:
    pts = []
    for i in range(n):
        ang = math.radians(rotation_deg + i * 360 / n)
        pts.append(f"{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}")
    return " ".join(pts)


def shape_svg(name: str) -> str:
    """Draw a 2D shape."""
    cx = cy = 100
    r = 82
    fill, stroke = "#FDEBD0", "#e67e22"
    if name == "circle":
        body = (
            f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='5'/>"
        )
    elif name == "square":
        s = 150
        body = (
            f"<rect x='{cx - s / 2}' y='{cy - s / 2}' width='{s}' height='{s}' "
            f"rx='4' fill='{fill}' stroke='{stroke}' stroke-width='5'/>"
        )
    elif name == "rectangle":
        w, hh = 175, 115
        body = (
            f"<rect x='{cx - w / 2}' y='{cy - hh / 2}' width='{w}' height='{hh}' "
            f"rx='4' fill='{fill}' stroke='{stroke}' stroke-width='5'/>"
        )
    else:
        pts = _regular_polygon_points(cx, cy, r, SHAPE_SIDES[name])
        body = (
            f"<polygon points='{pts}' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='5' stroke-linejoin='round'/>"
        )
    return f"<svg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'>{body}</svg>"


# cents -> (radius, fill, stroke, text color)
_COIN_STYLE = {
    25: (36, "#cdd6da", "#9aa6ac", "#37474f"),
    10: (26, "#cdd6da", "#9aa6ac", "#37474f"),
    5: (31, "#cdd6da", "#9aa6ac", "#37474f"),
    1: (28, "#d8a07a", "#a9714a", "#5d4037"),
}
_COIN_ORDER = (25, 10, 5, 1)
_COIN_NAMES = {
    25: ("quarter", "quarters"),
    10: ("dime", "dimes"),
    5: ("nickel", "nickels"),
    1: ("penny", "pennies"),
}


def coins_svg(counts: dict) -> str:
    """Draw a set of US coins from {cents: count}."""
    coins = []
    for c in _COIN_ORDER:
        coins += [c] * counts.get(c, 0)
    per_row, cell = 4, 84
    n = len(coins)
    rows = max(1, (n + per_row - 1) // per_row)
    w, h = per_row * cell, rows * cell
    p = [f"<svg viewBox='0 0 {w} {h}' xmlns='http://www.w3.org/2000/svg'>"]
    for idx, c in enumerate(coins):
        col, row = idx % per_row, idx // per_row
        ccx, ccy = col * cell + cell / 2, row * cell + cell / 2
        rr, fill, stroke, tcol = _COIN_STYLE[c]
        p.append(
            f"<circle cx='{ccx}' cy='{ccy}' r='{rr}' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='3'/>"
        )
        p.append(
            f"<text x='{ccx}' y='{ccy + 6}' text-anchor='middle' font-size='18' "
            f"font-weight='bold' fill='{tcol}' font-family='Arial'>{c}¢</text>"
        )
    p.append("</svg>")
    return "".join(p)


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------
def _gen_time(granularity: int) -> List[VisualProblem]:
    """Clock-reading cards ordered o'clock -> half -> quarter -> 5-minute."""
    groups = [[0], [30], [15, 45], [5, 10, 20, 25, 35, 40, 50, 55]]
    minutes = [m for g in groups for m in g if m % granularity == 0]
    problems = []
    for m in minutes:  # already difficulty-ordered
        for h in range(1, 13):
            label = f"{h}:{m:02d}"
            problems.append(VisualProblem(
                kind="time",
                key=f"time:{label}",
                image_key=f"clock_{h}_{m:02d}",
                svg=clock_svg(h, m),
                question="What time is it?",
                answer_label=label,
                prompt_text=f"a clock showing {label}",
                level=0,
            ))
    return problems


def _gen_shapes(shapes=None) -> List[VisualProblem]:
    """For each shape: a 'name it' card, plus a 'count sides' card for polygons."""
    names = shapes or list(SHAPE_SIDES.keys())
    names = sorted(names, key=lambda nm: SHAPE_SIDES[nm])
    problems = []
    for name in names:
        sides = SHAPE_SIDES[name]
        svg = shape_svg(name)
        problems.append(VisualProblem(
            kind="shape",
            key=f"shape:{name}:name",
            image_key=f"shape_{name}_name",
            svg=svg,
            question="What shape is this?",
            answer_label=name,
            prompt_text=f"a {name} shape",
            level=0,
        ))
        if sides >= 3:  # circle has no straight sides -> skip its 'sides' card
            problems.append(VisualProblem(
                kind="shape",
                key=f"shape:{name}:sides",
                image_key=f"shape_{name}_sides",
                svg=svg,
                question="How many sides does this shape have?",
                answer_label=str(sides),
                prompt_text=f"a {name} (count its sides)",
                level=0,
            ))
    return problems


def _money_label(total: int) -> str:
    if total < 100:
        return f"{total}¢"
    return f"${total // 100}.{total % 100:02d}"


def _coins_words(counts: dict) -> str:
    parts = []
    for c in _COIN_ORDER:
        k = counts.get(c, 0)
        if k:
            sing, plur = _COIN_NAMES[c]
            parts.append(f"{k} {sing if k == 1 else plur}")
    return ", ".join(parts)


def _gen_money(max_cents: int, max_coins: int) -> List[VisualProblem]:
    """Coin-counting cards, ordered by total amount then coin count."""
    combos = []
    for q in range(0, 4):
        for d in range(0, 6):
            for n in range(0, 4):
                for pn in range(0, 5):
                    ncoins = q + d + n + pn
                    if ncoins == 0 or ncoins > max_coins:
                        continue
                    total = 25 * q + 10 * d + 5 * n + pn
                    if total == 0 or total > max_cents:
                        continue
                    combos.append((total, ncoins, q, d, n, pn))
    combos.sort(key=lambda t: (t[0], t[1]))

    problems = []
    for total, _ncoins, q, d, n, pn in combos:
        counts = {25: q, 10: d, 5: n, 1: pn}
        problems.append(VisualProblem(
            kind="money",
            key=f"money:{q}-{d}-{n}-{pn}",
            image_key=f"money_{q}q{d}d{n}n{pn}p",
            svg=coins_svg(counts),
            question="How much money is this?",
            answer_label=_money_label(total),
            prompt_text=_coins_words(counts),
            level=0,
        ))
    return problems


def generate_visual_problems(level_def: dict) -> List[VisualProblem]:
    """Build ordered visual problems for a time/shape/money level."""
    kind = level_def["kind"]
    if kind == "time":
        problems = _gen_time(level_def.get("granularity_minutes", 5))
    elif kind == "shape":
        problems = _gen_shapes(level_def.get("shapes"))
    elif kind == "money":
        problems = _gen_money(
            level_def.get("max_cents", 100), level_def.get("max_coins", 6)
        )
    else:
        raise ValueError(f"Unknown visual kind {kind!r}")

    return _downsample(problems, level_def.get("count", 0))
