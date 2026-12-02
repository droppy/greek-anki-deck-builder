"""Deterministic math problem generator."""
import html
import random
from dataclasses import dataclass
from typing import List, Protocol

from .config import LEVELS, OP_COLORS, OP_SYMBOLS


class Problem(Protocol):
    """Shared interface consumed by the cache, generator, and deck_builder.

    Every concrete problem dataclass (MathProblem, MissingProblem,
    CompareProblem, FractionProblem, VisualProblem) implements this so the
    rest of the pipeline can stay polymorphic. Optional members (``svg``,
    ``image_key``, ``frac_op``, ``has_mirror``) are read with getattr.

    - key:          unique, stable cache/GUID key
    - kind:         "int" | "missing" | "compare" | "fraction" | "time" | "shape" | "money"
    - op:           drives the inline color and the op:: tag
    - display:      terminal/preview text, e.g. "1/4 + 2/4 = ?"
    - prompt_text:  plain text sent to Claude AND used to match the result back
    - answer_label: plain-text answer sent to Claude / shown in preview
    - problem_html: deck front (Problem field)
    - answer_html:  deck back (Answer field)
    """

    key: str
    kind: str
    op: str
    level: int
    position: int

    @property
    def display(self) -> str: ...
    @property
    def prompt_text(self) -> str: ...
    @property
    def answer_label(self) -> str: ...
    @property
    def problem_html(self) -> str: ...
    @property
    def answer_html(self) -> str: ...


@dataclass
class MathProblem:
    """A single integer arithmetic problem (add, subtract, multiply, divide)."""

    a: int
    b: int
    op: str  # "+", "-", "*", "/"
    answer: int
    level: int
    position: int = 0  # Controls Anki new-card ordering
    has_mirror: bool = False  # True when a!=b for commutative ops (+, *)

    @property
    def kind(self) -> str:
        return "int"

    @property
    def key(self) -> str:
        """Canonical cache key, e.g., '7+5'."""
        return f"{self.a}{self.op}{self.b}"

    @property
    def prompt_text(self) -> str:
        """Plain-text problem sent to Claude and used to match results back."""
        return self.display_no_question.split("\n")[0]

    @property
    def answer_label(self) -> str:
        """Plain-text answer sent to Claude / shown in preview."""
        return str(self.answer)

    @property
    def answer_html(self) -> str:
        """Answer rendered for the deck back (plain integer)."""
        return str(self.answer)

    @property
    def display(self) -> str:
        """Human-readable display, e.g., '7 + 5 = ?'."""
        sym = OP_SYMBOLS.get(self.op, self.op)
        line1 = f"{self.a} {sym} {self.b} = ?"
        if self.has_mirror:
            line2 = f"{self.b} {sym} {self.a} = ?"
            return f"{line1}\n{line2}"
        return line1

    @property
    def display_no_question(self) -> str:
        """Display without '= ?', e.g., '7 + 5'."""
        sym = OP_SYMBOLS.get(self.op, self.op)
        line1 = f"{self.a} {sym} {self.b}"
        if self.has_mirror:
            line2 = f"{self.b} {sym} {self.a}"
            return f"{line1}\n{line2}"
        return line1

    @property
    def problem_html(self) -> str:
        """Problem with operation-specific color as inline style."""
        color = OP_COLORS.get(self.op, "#2c3e50")
        sym = OP_SYMBOLS.get(self.op, self.op)
        line1 = f"{self.a} {sym} {self.b} = ?"
        if self.has_mirror:
            line2 = f"{self.b} {sym} {self.a} = ?"
            return (
                f'<span style="color:{color}">{line1}</span>'
                f"<br>"
                f'<span style="color:{color}">{line2}</span>'
            )
        return f'<span style="color:{color}">{line1}</span>'


@dataclass
class MissingProblem:
    """A missing-operand problem, e.g. '3 + ? = 7' or '? × 4 = 12'.

    ``a`` is the visible operand, ``result`` the visible total, ``answer`` the
    hidden operand. ``slot`` selects which side the blank is on ("right" =>
    "a op ? = result", "left" => "? op a = result"); for the commutative ops
    we support (+, ×) the answer is the same either way, so slot only changes
    presentation.
    """

    a: int
    result: int
    op: str          # "+" or "*"
    answer: int
    slot: str        # "right" | "left"
    level: int
    position: int = 0

    @property
    def kind(self) -> str:
        return "missing"

    @property
    def key(self) -> str:
        if self.slot == "left":
            return f"?{self.op}{self.a}={self.result}"
        return f"{self.a}{self.op}?={self.result}"

    @property
    def display(self) -> str:
        sym = OP_SYMBOLS.get(self.op, self.op)
        if self.slot == "left":
            return f"? {sym} {self.a} = {self.result}"
        return f"{self.a} {sym} ? = {self.result}"

    @property
    def prompt_text(self) -> str:
        return self.display

    @property
    def answer_label(self) -> str:
        return str(self.answer)

    @property
    def answer_html(self) -> str:
        return str(self.answer)

    @property
    def problem_html(self) -> str:
        color = OP_COLORS.get(self.op, "#2c3e50")
        return f'<span style="color:{color}">{html.escape(self.display)}</span>'


@dataclass
class CompareProblem:
    """A comparison problem, e.g. '45 ? 54' whose answer is '<', '>' or '='."""

    a: int
    b: int
    level: int
    position: int = 0

    @property
    def kind(self) -> str:
        return "compare"

    @property
    def op(self) -> str:
        return "cmp"

    @property
    def answer(self) -> str:
        if self.a < self.b:
            return "<"
        if self.a > self.b:
            return ">"
        return "="

    @property
    def key(self) -> str:
        return f"{self.a}?{self.b}"

    @property
    def display(self) -> str:
        return f"{self.a} ? {self.b}"

    @property
    def prompt_text(self) -> str:
        return f"{self.a} ? {self.b}"

    @property
    def answer_label(self) -> str:
        return self.answer

    @property
    def answer_html(self) -> str:
        return html.escape(self.answer)

    @property
    def problem_html(self) -> str:
        color = OP_COLORS.get("cmp", "#16a085")
        return f'<span style="color:{color}">{self.a} ? {self.b}</span>'


def _generate_addition(a_range: tuple, b_range: tuple) -> List[MathProblem]:
    """Generate addition problems, combining commutative pairs on one card."""
    problems = []
    seen = set()
    for a in range(a_range[0], a_range[1] + 1):
        for b in range(b_range[0], b_range[1] + 1):
            canonical = (min(a, b), max(a, b))
            if canonical in seen:
                continue
            seen.add(canonical)
            problems.append(MathProblem(
                a=a, b=b, op="+", answer=a + b, level=0,
                has_mirror=(a != b),
            ))
    return problems


def _generate_subtraction(a_range: tuple, b_range: tuple) -> List[MathProblem]:
    """Generate subtraction problems where result >= 0."""
    problems = []
    for a in range(a_range[0], a_range[1] + 1):
        for b in range(b_range[0], b_range[1] + 1):
            if a >= b:
                problems.append(
                    MathProblem(a=a, b=b, op="-", answer=a - b, level=0)
                )
    return problems


def _generate_multiplication(a_range: tuple, b_range: tuple) -> List[MathProblem]:
    """Generate multiplication problems, combining commutative pairs on one card."""
    problems = []
    seen = set()
    for a in range(a_range[0], a_range[1] + 1):
        for b in range(b_range[0], b_range[1] + 1):
            canonical = (min(a, b), max(a, b))
            if canonical in seen:
                continue
            seen.add(canonical)
            problems.append(MathProblem(
                a=a, b=b, op="*", answer=a * b, level=0,
                has_mirror=(a != b),
            ))
    return problems


def _generate_division(a_range: tuple, b_range: tuple) -> List[MathProblem]:
    """Generate exact division problems.

    a_range is the quotient range, b_range is the divisor range.
    The dividend = quotient * divisor.
    """
    problems = []
    for quotient in range(a_range[0], a_range[1] + 1):
        for divisor in range(b_range[0], b_range[1] + 1):
            dividend = quotient * divisor
            problems.append(
                MathProblem(
                    a=dividend, b=divisor, op="/", answer=quotient, level=0
                )
            )
    return problems


_GENERATORS = {
    "+": _generate_addition,
    "-": _generate_subtraction,
    "*": _generate_multiplication,
    "/": _generate_division,
}


_OP_FUNCS = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": lambda a, b: a // b if b != 0 else 0,
}


def _problems_from_pairs(pairs, op: str) -> List[MathProblem]:
    """Build problems from an explicit list of (a, b) pairs.

    For commutative ops (+, *), pairs are de-duped in canonical (min, max)
    form and rendered as a single card with `has_mirror=True` when a != b.
    """
    compute = _OP_FUNCS[op]
    commutative = op in ("+", "*")
    problems = []
    seen = set()
    for a, b in pairs:
        if commutative:
            canonical = (min(a, b), max(a, b))
            if canonical in seen:
                continue
            seen.add(canonical)
            problems.append(MathProblem(
                a=a, b=b, op=op, answer=compute(a, b), level=0,
                has_mirror=(a != b),
            ))
        else:
            problems.append(MathProblem(
                a=a, b=b, op=op, answer=compute(a, b), level=0,
            ))
    return problems


def _downsample(items: List, count: int) -> List:
    """Deterministically keep ~count evenly-spaced items (stable across runs)."""
    if count <= 0 or len(items) <= count:
        return items
    step = len(items) / count
    return [items[int(i * step)] for i in range(count)]


def _keep_subset(items: List, keep: int) -> List:
    """Keep a fixed random ``keep``-sized subset of ``items`` (order preserved).

    Seeded, so every build picks the same cards. The shuffle depends only on
    ``len(items)``, so a smaller ``keep`` is always a subset of a larger one --
    lowering it never brings in a card Anki hasn't already seen.
    """
    if keep <= 0 or len(items) <= keep:
        return items
    idx = list(range(len(items)))
    random.Random(0).shuffle(idx)
    return [items[i] for i in sorted(idx[:keep])]


def _generate_int_level(level_def: dict) -> List[MathProblem]:
    """Build and de-dupe the integer problems for an "int" level (unordered).

    Honors optional ``max_result`` (cap on the answer) and ``count``
    (deterministic downsample, for big two-digit ranges that would otherwise
    produce thousands of cards).
    """
    ops = level_def["ops"]
    pairs = level_def.get("pairs")

    all_problems = []
    if pairs is not None:
        for op in ops:
            all_problems.extend(_problems_from_pairs(pairs, op))
    else:
        a_range = level_def["a_range"]
        b_range = level_def["b_range"]
        for op in ops:
            all_problems.extend(_GENERATORS[op](a_range, b_range))

    # Deduplicate by key (e.g. mixed levels combine ops with overlapping ranges)
    seen = set()
    unique = []
    for p in all_problems:
        if p.key not in seen:
            seen.add(p.key)
            unique.append(p)

    max_result = level_def.get("max_result")
    if max_result is not None:
        unique = [p for p in unique if p.answer <= max_result]

    return _downsample(unique, level_def.get("count", 0))


def generate_problems(level: int) -> List:
    """Generate all problems for a level, ordered easiest→hardest with variety.

    Dispatches on the level's ``kind`` (default "int"); fraction and visual
    kinds live in sibling modules and are imported lazily. Returns problems
    with ``level`` and ``position`` set.
    """
    if level not in LEVELS:
        raise ValueError(f"Unknown level {level}. Valid levels: {sorted(LEVELS.keys())}")

    level_def = LEVELS[level]
    kind = level_def.get("kind", "int")

    if kind == "int":
        problems = _generate_int_level(level_def)
        if not level_def.get("keep_order"):
            problems = _smart_order(problems)
    elif kind == "missing":
        problems = _generate_missing_level(level_def)
    elif kind == "compare":
        problems = _generate_compare_level(level_def)
    elif kind == "fraction":
        from .fraction_problems import generate_fraction_problems
        problems = generate_fraction_problems(level_def)
    elif kind in ("time", "shape", "money"):
        from .visual_problems import generate_visual_problems
        problems = generate_visual_problems(level_def)
    elif kind in ("eur_count", "eur_total", "eur_change"):
        from .euro_problems import generate_euro_problems
        problems = generate_euro_problems(level_def)
    else:
        raise ValueError(f"Unknown level kind {kind!r} for level {level}")

    # Optional ``keep``: shrink any level to a fixed random subset of its cards
    problems = _keep_subset(problems, level_def.get("keep", 0))

    # Assign level and position (controls Anki new-card ordering)
    for i, p in enumerate(problems):
        p.level = level
        p.position = i

    return problems


def deduplicate_levels(levels: List[List]) -> List[List]:
    """Remove problems whose key already appeared in an earlier level.

    Preserves each level's internal order and keeps the earliest level's copy
    when overlapping levels (e.g. L1+L3 or L12+L25) are combined.
    """
    seen = set()
    deduped = []
    for group in levels:
        kept = []
        for p in group:
            if p.key not in seen:
                seen.add(p.key)
                kept.append(p)
        if kept:
            deduped.append(kept)
    return deduped


def interleave_levels(levels: List[List]) -> List:
    """Merge per-level problem lists so every stretch of the deck mixes levels.

    Each level keeps its own easy-to-hard order and is spread evenly over the
    whole deck (card i of an n-card level lands at (i + 0.5) / n). A day's new
    cards are then a few sums, a clock, a coin... instead of a 55-card wall of
    one kind.
    """
    placed = [
        ((i + 0.5) / len(group), li, p)
        for li, group in enumerate(levels)
        for i, p in enumerate(group)
    ]
    placed.sort(key=lambda t: (t[0], t[1]))
    return [p for _, _, p in placed]


def interleave_levels_banded(levels: List[List], band_size: int = 4) -> List:
    """Interleave levels in progressive bands of ``band_size`` topics at a time.

    When a deck combines 10-16 levels, flat interleaving introduces every topic
    on Day 1 (including fractions and division before single-digit sums).
    Banded interleaving mixes only ``band_size`` adjacent levels at a time so
    foundational levels lead and each day stays varied without overwhelming
    young learners. ``band_size <= 0`` falls back to flat interleaving.
    """
    non_empty = [g for g in levels if g]
    if band_size <= 0 or len(non_empty) <= band_size:
        return interleave_levels(non_empty)
    result = []
    for i in range(0, len(non_empty), band_size):
        result.extend(interleave_levels(non_empty[i : i + band_size]))
    return result


def _difficulty_score(p: MathProblem) -> float:
    """Assign a difficulty score to a problem.

    Lower = easier. Considers operation type, operand size, and answer.
    """
    op_weight = {"+": 0, "-": 1, "*": 2, "/": 3}[p.op]
    # Identity operations are trivially easy regardless of op type
    if p.op in ("+", "-") and p.b == 0:
        return 0.0 + p.a * 0.1
    if p.op == "*" and (p.a <= 1 or p.b <= 1):
        return 5.0 + max(p.a, p.b) * 0.1
    if p.op == "/" and p.b == 1:
        return 5.0 + p.a * 0.1
    # Doubles are easier (2+2, 3+3, 4×4)
    double_bonus = -2.0 if p.a == p.b else 0.0
    # Round answers are easier (10, 20)
    round_bonus = -1.0 if p.answer % 10 == 0 and p.answer > 0 else 0.0

    return (
        op_weight * 30
        + max(p.a, p.b) * 2
        + p.answer * 0.5
        + double_bonus
        + round_bonus
    )


def _smart_order(problems: List[MathProblem]) -> List[MathProblem]:
    """Order problems for engaging learning: progressive difficulty with variety.

    Strategy:
    1. Score each problem by difficulty
    2. Divide into tiers (buckets of ~8-12 problems)
    3. Within each tier, pick cards to maximize variety:
       - Alternate operations when possible
       - Avoid consecutive same first-operand
       - Avoid consecutive same answer
    """
    if not problems:
        return problems

    # Score and sort by difficulty
    scored = [(p, _difficulty_score(p)) for p in problems]
    scored.sort(key=lambda x: x[1])

    # Divide into tiers
    tier_size = max(8, len(scored) // 15)
    tiers = []
    for i in range(0, len(scored), tier_size):
        tier = [p for p, _ in scored[i : i + tier_size]]
        tiers.append(tier)

    # Within each tier, pick cards for maximum variety
    result = []
    for tier in tiers:
        result.extend(_interleave_tier(tier))

    return result


def _interleave_tier(tier: List[MathProblem]) -> List[MathProblem]:
    """Reorder a tier of similar-difficulty problems for variety.

    Greedy: always pick the card most different from the previous one.
    """
    if len(tier) <= 1:
        return tier

    remaining = list(tier)
    ordered = [remaining.pop(0)]

    while remaining:
        prev = ordered[-1]
        best_idx = 0
        best_score = -1

        for i, candidate in enumerate(remaining):
            variety = 0
            # Different operation → big bonus
            if candidate.op != prev.op:
                variety += 10
            # Different first operand
            if candidate.a != prev.a:
                variety += 5
            # Different second operand
            if candidate.b != prev.b:
                variety += 3
            # Different answer
            if candidate.answer != prev.answer:
                variety += 2
            # Not adjacent numbers
            if abs(candidate.a - prev.a) > 1:
                variety += 1

            if variety > best_score:
                best_score = variety
                best_idx = i

        ordered.append(remaining.pop(best_idx))

    return ordered


def _interleave_by_text(items: List) -> List:
    """Greedy variety reorder using only protocol fields (safe for any kind).

    Unlike ``_interleave_tier`` this never does numeric math on operands, so it
    works for MissingProblem / CompareProblem (and anything else).
    """
    if len(items) <= 2:
        return items
    remaining = list(items)
    ordered = [remaining.pop(0)]
    while remaining:
        prev = ordered[-1]
        best_idx, best_score = 0, -1
        for i, c in enumerate(remaining):
            score = 0
            if getattr(c, "op", None) != getattr(prev, "op", None):
                score += 4
            if c.answer_label != prev.answer_label:
                score += 2
            if c.prompt_text[:3] != prev.prompt_text[:3]:
                score += 1
            if score > best_score:
                best_score, best_idx = score, i
        ordered.append(remaining.pop(best_idx))
    return ordered


def _order_simple(problems: List, score_fn) -> List:
    """Sort by difficulty then interleave within tiers for variety."""
    if not problems:
        return problems
    scored = sorted(problems, key=score_fn)
    tier_size = max(8, len(scored) // 15)
    result = []
    for i in range(0, len(scored), tier_size):
        result.extend(_interleave_by_text(scored[i : i + tier_size]))
    return result


def _generate_missing_level(level_def: dict) -> List[MissingProblem]:
    """Missing-operand problems (number bonds / missing factor).

    For each visible operand ``a`` and second operand ``b`` we emit the blank
    on both sides ("a op ? = r" and "? op a = r") for variety.
    """
    ops = level_def.get("ops", ["+"])
    a_range = level_def["a_range"]
    b_range = level_def["b_range"]
    max_result = level_def.get("max_result")

    problems = []
    seen = set()
    for op in ops:
        for a in range(a_range[0], a_range[1] + 1):
            for b in range(b_range[0], b_range[1] + 1):
                if op == "+":
                    result = a + b
                elif op == "*":
                    result = a * b
                else:
                    continue
                if max_result is not None and result > max_result:
                    continue
                for slot in ("right", "left"):
                    p = MissingProblem(
                        a=a, result=result, op=op, answer=b, slot=slot, level=0
                    )
                    if p.key in seen:
                        continue
                    seen.add(p.key)
                    problems.append(p)

    def score(p):
        op_offset = 0 if p.op == "+" else 40
        return p.result + op_offset + p.answer * 0.3

    ordered = _order_simple(problems, score)
    return _downsample(ordered, level_def.get("count", 0))


def _generate_compare_level(level_def: dict) -> List[CompareProblem]:
    """Comparison problems spread across magnitudes and gaps.

    ``deltas`` controls how far apart the two numbers are (0 => equal); ``step``
    thins the base values so a wide range doesn't explode the card count.
    """
    lo, hi = level_def["a_range"]
    deltas = level_def.get("deltas", [0, 1, 3, 12, 30])
    step = level_def.get("step", 1)

    problems = []
    seen = set()
    for a in range(lo, hi + 1, step):
        for d in deltas:
            for b in (a + d, a - d):
                if b < lo or b > hi:
                    continue
                if (a, b) in seen:
                    continue
                seen.add((a, b))
                problems.append(CompareProblem(a=a, b=b, level=0))

    def score(p):
        # Closer numbers are harder; bigger magnitudes are harder.
        closeness = max(0, 10 - abs(p.a - p.b))
        return max(p.a, p.b) + closeness
    ordered = _order_simple(problems, score)
    return _downsample(ordered, level_def.get("count", 0))


def level_problem_count(level: int) -> int:
    """Return the number of problems in a level without generating them all."""
    return len(generate_problems(level))


def normalize_problem_key(key: str) -> str:
    """Normalize a problem key: strip spaces, canonical form."""
    return key.replace(" ", "")
