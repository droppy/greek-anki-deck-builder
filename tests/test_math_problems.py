"""Deterministic tests for math_anki problem generation (no API calls).

Run with:  pytest tests/ -q
"""
from math_anki.config import LEVELS
from math_anki.problems import CompareProblem, MissingProblem, generate_problems
from math_anki.fraction_problems import (
    _frac_text,
    _gen_addsub_like,
    _gen_addsub_unlike,
    _gen_mul,
    _gen_simplify,
    reduce,
)
from math_anki.visual_problems import SHAPE_SIDES, clock_svg, coins_svg, shape_svg


def _find(problems, key):
    for p in problems:
        if p.key == key:
            return p
    return None


# --------------------------------------------------------------------------
# Fraction helpers
# --------------------------------------------------------------------------
def test_reduce():
    assert reduce(3, 6) == (1, 2)
    assert reduce(4, 6) == (2, 3)
    assert reduce(2, 8) == (1, 4)
    assert reduce(5, 5) == (1, 1)
    assert reduce(0, 4) == (0, 1)


def test_frac_text():
    assert _frac_text(3, 4) == "3/4"
    assert _frac_text(3, 1) == "3"   # whole number, no bar
    assert _frac_text(0, 5) == "0"


# --------------------------------------------------------------------------
# Fraction generators
# --------------------------------------------------------------------------
def test_addsub_like_keeps_denominator():
    probs = _gen_addsub_like((2, 6), simplify_answer=False)
    p = _find(probs, "f:1/4+1/4")
    assert p is not None
    assert p.answer == (2, 4) and p.answer_label == "2/4"   # NOT reduced to 1/2
    sub = _find(probs, "f:3/4-1/4")
    assert sub is not None and sub.answer == (2, 4)


def test_simplify():
    probs = _gen_simplify((2, 5), max_multiplier=3)
    assert _find(probs, "f:simp:3/6").answer == (1, 2)
    assert _find(probs, "f:simp:4/6").answer == (2, 3)
    assert _find(probs, "f:simp:2/8").answer == (1, 4)


def test_multiply_is_reduced():
    probs = _gen_mul((2, 4), include_whole=True, whole_max=4)
    assert _find(probs, "f:1/2*1/3").answer == (1, 6)
    assert _find(probs, "f:1/2*2").answer == (1, 1)         # whole-number result


def test_unlike_denominators():
    probs = _gen_addsub_unlike((2, 5), simplify_answer=True)
    assert _find(probs, "f:1/2+1/3").answer == (5, 6)
    assert _find(probs, "f:2/3-1/2").answer == (1, 6)


def test_fraction_html_is_stacked():
    ps = generate_problems(15)
    p = _find(ps, "f:1/4+1/4")
    assert '<span class="frac">' in p.problem_html
    assert '<span class="num">2</span>' in p.answer_html  # answer 2/4 stacked
    # a commutative add with DISTINCT operands shows both orders (mirror -> <br>)
    mirror = _find(ps, "f:1/3+2/3")
    assert mirror is not None and mirror.has_mirror
    assert "<br>" in mirror.problem_html


# --------------------------------------------------------------------------
# Compare / missing kinds
# --------------------------------------------------------------------------
def test_compare_answers():
    assert CompareProblem(a=45, b=54, level=0).answer == "<"
    assert CompareProblem(a=7, b=3, level=0).answer == ">"
    assert CompareProblem(a=5, b=5, level=0).answer == "="
    assert CompareProblem(a=45, b=54, level=0).key == "45?54"


def test_missing_addend():
    p = MissingProblem(a=3, result=7, op="+", answer=4, slot="right", level=0)
    assert p.answer == 4
    assert p.key == "3+?=7"
    assert p.display == "3 + ? = 7"
    left = MissingProblem(a=3, result=7, op="+", answer=4, slot="left", level=0)
    assert left.key == "?+3=7" and left.display == "? + 3 = 7"


def test_keep_subset_is_stable_and_nested():
    from math_anki.problems import _keep_subset

    items = list(range(110))
    k30 = _keep_subset(items, 30)
    assert len(k30) == 30 and k30 == sorted(k30)
    assert k30 == _keep_subset(items, 30)  # same cards every build
    assert set(k30) <= set(_keep_subset(items, 40))  # shrinking never adds cards
    assert _keep_subset(items, 0) == items


def test_interleave_levels_mixes_and_keeps_each_order():
    from math_anki.problems import interleave_levels

    a, b, c = list("abcdefgh"), [1, 2, 3, 4], ["X", "Y"]
    merged = interleave_levels([a, b, c])
    assert sorted(map(str, merged)) == sorted(map(str, a + b + c))
    for group in (a, b, c):  # each level keeps its own order
        assert [x for x in merged if x in group] == group
    assert {type(x) for x in merged[:4]} == {str, int}  # early cards are mixed


def test_euro_levels():
    from math_anki.euro_problems import _COIN_SPEC, _NOTE_SPEC, SHOP_ITEMS, euro_label

    assert (euro_label(45), euro_label(290), euro_label(1700)) == ("45c", "€2.90", "€17")
    for lv in (26, 27, 28):
        ps = generate_problems(lv)
        keys = [p.key for p in ps]
        assert ps and len(keys) == len(set(keys))
        assert all(k.startswith("eur:") for k in keys)  # never collides with other kinds
        assert not any(" " in k for k in keys)  # the cache strips spaces from keys
        # the hint matcher keys on prompt_text, so it must be unique per level
        assert len({p.prompt_text for p in ps}) == len(ps)

    values = {**{d: d for d in _COIN_SPEC}, **{d: d for d in _NOTE_SPEC}}
    for p in generate_problems(26):
        pieces = [x.split("x") for x in p.key.split(":")[2].split("-")]
        assert p.answer_cents == sum(values[int(d)] * int(k) for d, k in pieces)
        assert "<svg" in p.svg and p.image_key in p.problem_html

    price = {name: c for name, _e, c in SHOP_ITEMS}
    for p in generate_problems(27):
        a, b = p.prompt_text.split(" + ")
        assert p.answer_cents == price[a.rsplit(" ", 1)[0]] + price[b.rsplit(" ", 1)[0]] <= 1000
    for p in generate_problems(28):
        paid = int(p.key.split("/")[1])
        assert 0 < p.answer_cents < paid


def test_grade2_division_level():
    ps = generate_problems(25)
    keys = [p.key for p in ps]
    assert len(keys) == len(set(keys)) == 37
    assert all(p.op == "/" and p.a == p.answer * p.b for p in ps)
    assert all(p.b <= 5 or p.answer == 1 for p in ps)  # beyond ÷5 only n÷n
    assert set(keys) <= {p.key for p in generate_problems(12)}  # no duplicates later
    assert keys[:3] == ["1/1", "2/1", "2/2"]  # listed order kept, rules first


def test_missing_factor_generator():
    # Level 13 downsamples to a fixed count, so verify the invariant across all
    # surviving cards rather than a single (possibly-dropped) key.
    ps = generate_problems(13)
    assert ps and all(p.op == "*" for p in ps)
    for p in ps:
        assert p.result == p.a * p.answer  # the missing factor is correct


# --------------------------------------------------------------------------
# Visual kinds
# --------------------------------------------------------------------------
def test_visual_svgs():
    assert "<svg" in clock_svg(3, 45)
    assert "<svg" in shape_svg("hexagon")
    assert "<svg" in coins_svg({25: 2, 10: 1, 5: 1, 1: 2})
    assert SHAPE_SIDES["hexagon"] == 6
    assert SHAPE_SIDES["octagon"] == 8


def test_visual_problems_carry_image():
    for n in (22, 23, 24):
        for p in generate_problems(n):
            assert p.svg and "<svg" in p.svg
            assert p.image_key and " " not in p.image_key and ":" not in p.image_key
            assert f'src="{p.image_key}.png"' in p.problem_html


# --------------------------------------------------------------------------
# Whole-suite invariants (these protect the shared cache)
# --------------------------------------------------------------------------
def test_all_levels_generate():
    for n in LEVELS:
        ps = generate_problems(n)
        assert len(ps) > 0
        for i, p in enumerate(ps):
            assert p.level == n
            assert p.position == i
            assert p.key and p.prompt_text and p.answer_label
            assert p.problem_html and p.answer_html


def test_within_level_key_uniqueness():
    for n in LEVELS:
        keys = [p.key for p in generate_problems(n)]
        assert len(keys) == len(set(keys)), f"level {n} has duplicate keys"


def test_no_cross_kind_key_collision():
    """A key must always identify the SAME problem (same kind + answer).

    Integer problems legitimately recur across overlapping levels (level 3
    includes level 1+2 ops, etc.) -- that's fine because they're identical. What
    must never happen is two DIFFERENT problems sharing a key.
    """
    by_key = {}
    for n in LEVELS:
        for p in generate_problems(n):
            sig = (p.kind, p.answer_label)
            if p.key in by_key:
                assert by_key[p.key] == sig, f"collision on {p.key}"
            by_key[p.key] = sig


def test_fraction_keys_are_prefixed():
    for n in (15, 16, 17, 18, 19, 20, 21):
        assert all(p.key.startswith("f:") for p in generate_problems(n))
