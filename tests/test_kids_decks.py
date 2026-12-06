"""Offline unit tests for kids decks: math_anki, russian_abc, russian_dict."""
from math_anki.cache import MathCardCache
from math_anki.config import CARD_CSS as MATH_CSS
from math_anki.problems import (
    CompareProblem,
    deduplicate_levels,
    generate_problems,
    interleave_levels_banded,
)
from math_anki.visual_problems import clock_svg

from russian_abc.config import CARD_CSS as ABC_CSS, CARD_QFMT as ABC_QFMT
from russian_abc.deck_builder import build_note_data as abc_build_note_data
from russian_abc.letters import PEDAGOGICAL_ORDER, get_all_letters

from russian_dict.cache import DictCache
from russian_dict.config import CARD2_QFMT as DICT_RECALL_QFMT, CARD_CSS as DICT_CSS
from russian_dict.deck_builder import _safe_image_key, build_note_data as dict_build_note_data
from russian_dict.generator import sync_grammar_presets
from russian_dict.grammar_presets import GRAMMAR_PRESETS
from russian_dict.vocabulary import ALL_WORDS, RussianWord


# --------------------------------------------------------------------------
# math_anki tests
# --------------------------------------------------------------------------
def test_deduplicate_levels_removes_overlap():
    # L1 + L2 + L3: L3 is the union of L1 and L2, so L3 should be fully deduped away
    per_level = deduplicate_levels([generate_problems(1), generate_problems(2), generate_problems(3)])
    all_keys = [p.key for g in per_level for p in g]
    assert len(all_keys) == len(set(all_keys))
    # L25 is a subset of L12
    div_levels = deduplicate_levels([generate_problems(25), generate_problems(12)])
    div_keys = [p.key for g in div_levels for p in g]
    assert len(div_keys) == len(set(div_keys))


def test_interleave_levels_banded_keeps_early_levels_first():
    # 6 levels of 4 items each, band_size=2 -> first 8 items come ONLY from levels 0 & 1
    groups = [[f"L{lv}-{i}" for i in range(4)] for lv in range(6)]
    merged = interleave_levels_banded(groups, band_size=2)
    assert len(merged) == 24
    assert all(x.startswith(("L0-", "L1-")) for x in merged[:8])
    assert all(x.startswith(("L2-", "L3-")) for x in merged[8:16])
    assert all(x.startswith(("L4-", "L5-")) for x in merged[16:])


def test_clock_svg_has_minute_ticks():
    svg = clock_svg(3, 25)
    # 48 non-5-minute ticks + 12 hour ticks + 2 hands = 62 <line> elements
    assert svg.count("<line ") == 62


def test_shape_cards_reuse_single_image_key():
    shapes = generate_problems(23)
    hex_cards = [p for p in shapes if "hexagon" in p.key]
    assert len(hex_cards) == 2
    assert hex_cards[0].image_key == hex_cards[1].image_key == "shape_hexagon"


def test_plain_text_answers_for_type_in_compatibility():
    assert "<" not in CompareProblem(a=3, b=5, level=7).answer_html  # escaped '&lt;'
    for lv in (22, 23, 24, 26, 27, 28):
        for p in generate_problems(lv):
            assert "<span" not in p.answer_html


def test_math_cache_updates_created_at_on_refresh(tmp_path):
    db = tmp_path / "math.sq3"
    with MathCardCache(db) as cache:
        cache.store("2+3", 7, "hint1", "fact1", "easy", "m1")
        row1 = cache._get_conn().execute(
            "SELECT created_at, hint FROM card_cache WHERE problem_key='2+3'"
        ).fetchone()
        cache.store("2+3", 7, "hint2", "fact2", "medium", "m2")
        row2 = cache._get_conn().execute(
            "SELECT created_at, hint FROM card_cache WHERE problem_key='2+3'"
        ).fetchone()
        assert row2["hint"] == "hint2"
        assert row2["created_at"] >= row1["created_at"]


def test_kids_decks_have_dark_mode_css():
    for css in (MATH_CSS, ABC_CSS, DICT_CSS):
        assert ".nightMode" in css
        assert "prefers-color-scheme: dark" in css


# --------------------------------------------------------------------------
# russian_abc tests
# --------------------------------------------------------------------------
def test_russian_abc_front_has_no_name_spoiler():
    assert "{{Letter}}" in ABC_QFMT
    assert "{{Name}}" not in ABC_QFMT


def test_russian_abc_letter_type_css_matches_html():
    letters = get_all_letters("pedagogical")
    assert len(letters) == 33
    assert len(PEDAGOGICAL_ORDER) == 33
    assert [lt.lower for lt in letters[:5]] == ["а", "к", "м", "о", "т"]

    vowel = next(lt for lt in letters if lt.letter_type == "vowel")
    note, _media = abc_build_note_data(vowel, cached=None)
    assert 'class="lt-vowel"' in note["letter"]
    assert ".card:has(.lt-vowel)" in ABC_CSS


# --------------------------------------------------------------------------
# russian_dict tests
# --------------------------------------------------------------------------
def test_russian_dict_vocabulary_integrity():
    keys = [w.key for w in ALL_WORDS]
    assert len(keys) == len(set(keys)), "Duplicate word keys in vocabulary.py"

    # Every grammar entry in vocabulary.py must have a matching GRAMMAR_PRESETS entry
    grammar_words = [w for w in ALL_WORDS if w.pos == "grammar"]
    assert grammar_words
    for w in grammar_words:
        assert w.key in GRAMMAR_PRESETS, f"Missing GRAMMAR_PRESETS entry for {w.russian!r}"


def test_russian_dict_grammar_recall_hides_visual(tmp_path):
    assert "recall-visual" in DICT_RECALL_QFMT
    assert ".recall-visual .grammar-visual" in DICT_CSS

    fake_img = tmp_path / "word_g.png"
    fake_img.write_bytes(b"png")
    gw = next(w for w in ALL_WORDS if w.pos == "grammar")
    note, media = dict_build_note_data(
        gw,
        cached={"translation": "Gender", "svg_content": "<svg/>"},
        rendered_images={_safe_image_key(gw.key): fake_img},
    )
    assert 'class="grammar-visual"' in note["visual"]
    assert fake_img in media


def test_russian_dict_long_phrase_gets_responsive_class():
    long_word = RussianWord("можно мне в туалет?", "may I go to the toilet?", "phrase", "school", "basic")
    note, _ = dict_build_note_data(long_word, cached=None)
    assert 'class="word-long"' in note["word"]


def test_russian_dict_sync_grammar_presets_overwrites_stale_cache(tmp_path):
    db = tmp_path / "dict.sq3"
    gw = next(w for w in ALL_WORDS if w.pos == "grammar")
    with DictCache(db) as cache:
        cache.store(gw.russian, 7, "girl", "STALE", "hand-written")
        cached = cache.get_batch([gw.russian], 7, "girl")
        assert cached[gw.key]["translation"] == "STALE"

        sync_grammar_presets([gw], 7, "girl", cache, cached)
        assert cached[gw.key]["translation"] == GRAMMAR_PRESETS[gw.key]["translation"]


def test_russian_dict_batch_auto_splits_on_truncation(monkeypatch):
    import json
    from types import SimpleNamespace
    import russian_dict.generator as gen_mod

    words = [
        RussianWord("яблоко", "apple", "noun", "food", "basic"),
        RussianWord("банан", "banana", "noun", "food", "basic"),
        RussianWord("сыр", "cheese", "noun", "food", "basic"),
        RussianWord("суп", "soup", "noun", "food", "basic"),
    ]
    calls = []

    class FakeMessages:
        def create(self, **kwargs):
            prompt = kwargs["messages"][0]["content"]
            present = [w.russian for w in words if f'"{w.russian}"' in prompt]
            calls.append(present)
            if len(present) > 2:
                return SimpleNamespace(
                    stop_reason="max_tokens",
                    usage=SimpleNamespace(output_tokens=16384),
                    content=[SimpleNamespace(type="text", text='[{"word": "яблоко"}, {"word": "бан')],
                )
            payload = [{"word": w, "translation": w} for w in present]
            return SimpleNamespace(
                stop_reason="end_turn",
                usage=SimpleNamespace(output_tokens=500),
                content=[SimpleNamespace(type="text", text=json.dumps(payload, ensure_ascii=False))],
            )

    class FakeAnthropic:
        def __init__(self, api_key=None):
            self.messages = FakeMessages()

    monkeypatch.setattr(gen_mod, "Anthropic", FakeAnthropic)
    results = gen_mod.generate_words_batch(words, age=8, gender="girl", api_key="fake-key")
    assert [r["word"] for r in results] == ["яблоко", "банан", "сыр", "суп"]
    assert len(calls) == 3  # 1 truncated batch of 4 -> split into 2 + 2
