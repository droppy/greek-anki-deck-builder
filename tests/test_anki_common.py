"""Offline unit tests for shared anki_common utilities."""
import hashlib
import pytest

from anki_common.anki_ids import deck_id_from_name, model_id_from_name
from anki_common.json_utils import ensure_list, extract_json
from anki_common.svg_renderer import (
    _load_manifest,
    _save_manifest,
    _svg_hash,
    _viewport_for_svg,
    render_svgs_batch,
)


def test_extract_json_fenced_and_raw():
    assert extract_json('```json\n[{"a": 1}]\n```') == [{"a": 1}]
    assert extract_json('Here is the result:\n{"x": "hello ] world"}') == {"x": "hello ] world"}
    # Bracket inside a string value must not prematurely close the array
    text = 'prefix [{"hint": "use [1] and ] here"}] suffix'
    assert extract_json(text) == [{"hint": "use [1] and ] here"}]


def test_extract_json_invalid_raises():
    with pytest.raises(ValueError):
        extract_json("not json at all")


def test_ensure_list():
    assert ensure_list({"a": 1}) == [{"a": 1}]
    assert ensure_list([1, 2]) == [1, 2]
    with pytest.raises(ValueError):
        ensure_list("nope")


def test_anki_ids_match_historical_sha256():
    name = "Kids Math (Levels 1,2)"
    expected_deck = int(hashlib.sha256(name.encode()).hexdigest()[:12], 16)
    expected_model = int(hashlib.sha256(f"model:{name}".encode()).hexdigest()[:12], 16)
    assert deck_id_from_name(name) == expected_deck
    assert model_id_from_name(name) == expected_model


def test_viewport_for_svg_preserves_aspect_ratio():
    # Wide euro-note viewBox: 360x180 -> 400x200
    assert _viewport_for_svg("<svg viewBox='0 0 360 180'></svg>", 400, 400) == (400, 200)
    # Square viewBox
    assert _viewport_for_svg('<svg viewBox="0 0 200 200"></svg>', 400, 400) == (400, 400)
    # Missing viewBox falls back to max dims
    assert _viewport_for_svg("<svg></svg>", 400, 400) == (400, 400)


def test_svg_batch_skips_playwright_when_cached(tmp_path):
    svg = "<svg viewBox='0 0 100 100'><circle cx='50' cy='50' r='40'/></svg>"
    png = tmp_path / "clock_1_00.png"
    png.write_bytes(b"fake-png")
    _save_manifest(tmp_path, {"clock_1_00": _svg_hash(svg, 400, 400, True)})

    # Should return immediately from cache without importing/launching Playwright
    rendered = render_svgs_batch([{"key": "clock_1_00", "svg": svg}], tmp_path)
    assert rendered == {"clock_1_00": png}
    assert _load_manifest(tmp_path)["clock_1_00"] == _svg_hash(svg, 400, 400, True)
