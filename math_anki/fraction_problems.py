"""Deterministic fraction problem generator.

Implements the "fraction" level kind dispatched from ``problems.generate_problems``.
Four fraction operations are supported (selected by a level's ``frac_op``):

  - add / sub with LIKE denominators ("addsub", like=True)  -> keep the denominator
  - simplify (3/6 = 1/2)                                     -> reduce to lowest terms
  - multiply (1/2 x 1/3 = 1/6, optionally 1/4 x 3)           -> answer reduced
  - add / sub with UNLIKE denominators ("addsub", like=False, advanced)

Fractions are (numerator, denominator) tuples. Cache keys are prefixed with
"f:" so they can never collide with integer keys (e.g. integer division "6/2").
"""
from dataclasses import dataclass
from math import gcd
from typing import List, Optional, Tuple

from .config import OP_COLORS, OP_SYMBOLS
from .problems import _downsample, _order_simple

Frac = Tuple[int, int]  # (numerator, denominator)


# ---------------------------------------------------------------------------
# Fraction helpers
# ---------------------------------------------------------------------------
def reduce(n: int, d: int) -> Frac:
    """Reduce a fraction to lowest terms (denominator kept positive)."""
    if d == 0:
        return (n, d)
    g = gcd(abs(n), abs(d)) or 1
    n, d = n // g, d // g
    if d < 0:
        n, d = -n, -d
    return (n, d)


def _frac_text(n: int, d: int) -> str:
    """Plain-text fraction: '3/4', or '3' when d==1, or '0' when n==0."""
    if n == 0:
        return "0"
    if d == 1:
        return str(n)
    return f"{n}/{d}"


def _frac_html(n: int, d: int) -> str:
    """Stacked-fraction HTML; plain integer when d==1 or n==0.

    The ``/`` is real text that the card CSS hides. Anki's editor and Browse
    list don't apply the note type's CSS, and without it the two spans would
    run together ("5/6" reads as "56"); with the slash it reads "5/6" there.
    """
    if n == 0:
        return "0"
    if d == 1:
        return str(n)
    return (
        f'<span class="frac"><span class="num">{n}</span>'
        f'<span class="slash">/</span>'
        f'<span class="den">{d}</span></span>'
    )


def _reduced_proper_fracs(denom_range: tuple) -> List[Frac]:
    """All reduced proper fractions n/d (0<n<d, gcd=1) with d in denom_range."""
    out = []
    for d in range(denom_range[0], denom_range[1] + 1):
        for n in range(1, d):
            if gcd(n, d) == 1:
                out.append((n, d))
    return out


# ---------------------------------------------------------------------------
# FractionProblem
# ---------------------------------------------------------------------------
@dataclass
class FractionProblem:
    """A single fraction problem (add, subtract, multiply, or simplify)."""

    a: Frac
    b: Optional[Frac]  # second operand; None for "simplify"
    op: str            # "+", "-", "*", or "simplify"
    answer: Frac
    frac_op: str       # "add" | "sub" | "mul" | "simplify"
    level: int
    position: int = 0
    has_mirror: bool = False  # commutative add/mul with distinct operands

    @property
    def kind(self) -> str:
        return "fraction"

    @property
    def key(self) -> str:
        if self.frac_op == "simplify":
            return f"f:simp:{_frac_text(*self.a)}"
        return f"f:{_frac_text(*self.a)}{self.op}{_frac_text(*self.b)}"

    @property
    def display(self) -> str:
        if self.frac_op == "simplify":
            return f"Simplify {_frac_text(*self.a)} = ?"
        sym = OP_SYMBOLS.get(self.op, self.op)
        line1 = f"{_frac_text(*self.a)} {sym} {_frac_text(*self.b)} = ?"
        if self.has_mirror:
            line2 = f"{_frac_text(*self.b)} {sym} {_frac_text(*self.a)} = ?"
            return f"{line1}\n{line2}"
        return line1

    @property
    def prompt_text(self) -> str:
        """Plain ASCII form Claude echoes back (primary line for mirrors)."""
        if self.frac_op == "simplify":
            return f"simplify {_frac_text(*self.a)}"
        return f"{_frac_text(*self.a)} {self.op} {_frac_text(*self.b)}"

    @property
    def answer_label(self) -> str:
        return _frac_text(*self.answer)

    @property
    def answer_html(self) -> str:
        return _frac_html(*self.answer)

    @property
    def problem_html(self) -> str:
        color = OP_COLORS.get(self.op, "#2c3e50")
        if self.frac_op == "simplify":
            return (
                f'<span style="color:{color}">Simplify '
                f"{_frac_html(*self.a)} = ?</span>"
            )
        sym = OP_SYMBOLS.get(self.op, self.op)
        line1 = f"{_frac_html(*self.a)} {sym} {_frac_html(*self.b)} = ?"
        if self.has_mirror:
            line2 = f"{_frac_html(*self.b)} {sym} {_frac_html(*self.a)} = ?"
            return (
                f'<span style="color:{color}">{line1}</span><br>'
                f'<span style="color:{color}">{line2}</span>'
            )
        return f'<span style="color:{color}">{line1}</span>'


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------
def _gen_addsub_like(denom_range: tuple, simplify_answer: bool) -> List[FractionProblem]:
    """Add & subtract with LIKE denominators (numerators only)."""
    problems = []
    for d in range(denom_range[0], denom_range[1] + 1):
        if d < 2:
            continue
        # Addition: a/d + b/d, a+b <= d (allow == d -> "makes one whole")
        seen = set()
        for a in range(1, d):
            for b in range(1, d):
                if a + b > d:
                    continue
                canon = (min(a, b), max(a, b))
                if canon in seen:
                    continue
                seen.add(canon)
                ans = reduce(a + b, d) if simplify_answer else (a + b, d)
                problems.append(FractionProblem(
                    a=(a, d), b=(b, d), op="+", answer=ans, frac_op="add",
                    level=0, has_mirror=(a != b),
                ))
        # Subtraction: a/d - b/d, a>b
        for a in range(2, d + 1):
            for b in range(1, a):
                ans = reduce(a - b, d) if simplify_answer else (a - b, d)
                problems.append(FractionProblem(
                    a=(a, d), b=(b, d), op="-", answer=ans, frac_op="sub", level=0,
                ))
    return problems


def _gen_simplify(reduced_denom_range: tuple, max_multiplier: int) -> List[FractionProblem]:
    """Simplification: present k*p/k*q, answer is the reduced p/q."""
    problems = []
    seen = set()
    for p, q in _reduced_proper_fracs(reduced_denom_range):
        for k in range(2, max_multiplier + 1):
            n, d = p * k, q * k
            if (n, d) in seen:
                continue
            seen.add((n, d))
            problems.append(FractionProblem(
                a=(n, d), b=None, op="simplify", answer=(p, q),
                frac_op="simplify", level=0,
            ))
    return problems


def _gen_mul(denom_range: tuple, include_whole: bool, whole_max: int) -> List[FractionProblem]:
    """Multiply fractions (answers reduced); optionally fraction x whole."""
    fracs = _reduced_proper_fracs(denom_range)
    problems = []
    seen = set()

    # fraction x fraction (combine commutative pairs)
    for i, (n1, d1) in enumerate(fracs):
        for n2, d2 in fracs[i:]:
            key = ((n1, d1), (n2, d2))
            if key in seen:
                continue
            seen.add(key)
            ans = reduce(n1 * n2, d1 * d2)
            problems.append(FractionProblem(
                a=(n1, d1), b=(n2, d2), op="*", answer=ans, frac_op="mul",
                level=0, has_mirror=((n1, d1) != (n2, d2)),
            ))

    # fraction x whole number
    if include_whole:
        for n, d in fracs:
            for w in range(2, whole_max + 1):
                ans = reduce(n * w, d)
                problems.append(FractionProblem(
                    a=(n, d), b=(w, 1), op="*", answer=ans, frac_op="mul",
                    level=0, has_mirror=True,
                ))
    return problems


def _gen_addsub_unlike(denom_range: tuple, simplify_answer: bool) -> List[FractionProblem]:
    """Add & subtract with UNLIKE denominators (common denominator; advanced)."""
    fracs = _reduced_proper_fracs(denom_range)
    problems = []
    add_seen = set()
    for n1, d1 in fracs:
        for n2, d2 in fracs:
            if d1 == d2:
                continue  # unlike denominators only
            # Addition (commutative): a1/d1 + a2/d2, keep sums < 1 to stay proper
            num = n1 * d2 + n2 * d1
            den = d1 * d2
            if num < den:  # proper result only
                canon = frozenset(((n1, d1), (n2, d2)))
                if canon not in add_seen:
                    add_seen.add(canon)
                    ans = reduce(num, den) if simplify_answer else (num, den)
                    problems.append(FractionProblem(
                        a=(n1, d1), b=(n2, d2), op="+", answer=ans, frac_op="add",
                        level=0, has_mirror=((n1, d1) != (n2, d2)),
                    ))
            # Subtraction: only when first is strictly larger
            if n1 * d2 > n2 * d1:
                sub_num = n1 * d2 - n2 * d1
                ans = reduce(sub_num, den) if simplify_answer else (sub_num, den)
                problems.append(FractionProblem(
                    a=(n1, d1), b=(n2, d2), op="-", answer=ans, frac_op="sub", level=0,
                ))
    return problems


_FRAC_OP_WEIGHT = {"add": 0, "sub": 1, "simplify": 2, "mul": 3}


def _fraction_score(p: FractionProblem) -> float:
    """Difficulty: bigger denominators harder; op type as a tie-breaker."""
    da = p.a[1]
    db = p.b[1] if p.b else 1
    op_w = _FRAC_OP_WEIGHT.get(p.frac_op, 0)
    numer = p.a[0] + (p.b[0] if p.b else 0)
    return max(da, db) * 2 + op_w + numer * 0.1


def generate_fraction_problems(level_def: dict) -> List[FractionProblem]:
    """Build ordered fraction problems for a fraction level."""
    frac_op = level_def["frac_op"]

    if frac_op == "addsub":
        simplify_answer = level_def.get("simplify_answer", False)
        if level_def.get("like", True):
            problems = _gen_addsub_like(level_def["denom_range"], simplify_answer)
        else:
            problems = _gen_addsub_unlike(level_def["denom_range"], simplify_answer)
    elif frac_op == "simplify":
        problems = _gen_simplify(
            level_def["reduced_denom_range"], level_def.get("max_multiplier", 3)
        )
    elif frac_op == "mul":
        problems = _gen_mul(
            level_def["denom_range"],
            level_def.get("include_whole", False),
            level_def.get("whole_max", 3),
        )
    else:
        raise ValueError(f"Unknown frac_op {frac_op!r}")

    problems = _order_simple(problems, _fraction_score)
    return _downsample(problems, level_def.get("count", 0))
