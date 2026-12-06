"""Offline unit tests for shared anki_common utilities."""
import hashlib
import pytest

from anki_common.anki_ids import deck_id_from_name, model_id_from_name
from anki_common.json_utils import (
    TruncatedResponseError,
    check_response_complete,
    ensure_list,
    extract_json,
    extract_response_text,
)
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


def test_extract_json_truncated_array_does_not_return_first_object():
    truncated = '```json\n[\n  {"word": "вода", "translation": "water"},\n  {"word": "яблоко", "svg": "<svg'
    with pytest.raises(ValueError):
        extract_json(truncated)


def test_extract_json_malformed_array_does_not_return_first_object():
    malformed = '[{"word": "вода"}, {"word": bad_json}]'
    with pytest.raises(ValueError):
        extract_json(malformed)


def test_extract_json_handles_outer_object_and_prose_brackets():
    assert extract_json('{"items": [1, 2, 3]}') == {"items": [1, 2, 3]}
    assert extract_json('[Note] Here is the JSON: {"ok": true}') == {"ok": True}


def test_check_response_complete():
    from types import SimpleNamespace

    check_response_complete(SimpleNamespace(stop_reason="end_turn"))
    with pytest.raises(TruncatedResponseError, match="16384 output tokens"):
        check_response_complete(
            SimpleNamespace(
                stop_reason="max_tokens",
                usage=SimpleNamespace(output_tokens=16384),
            )
        )


def test_ensure_list():
    assert ensure_list({"a": 1}) == [{"a": 1}]
    assert ensure_list([1, 2]) == [1, 2]
    with pytest.raises(ValueError):
        ensure_list("nope")


def test_extract_response_text_skips_thinking_blocks():
    from types import SimpleNamespace

    resp = SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking="reasoning..."),
            SimpleNamespace(type="text", text='  [{"ok": true}]  '),
        ]
    )
    assert extract_response_text(resp) == '[{"ok": true}]'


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


def test_tts_batch_uses_cached_mp3(tmp_path, monkeypatch):
    import hashlib
    import sys
    import types
    import anki_common.tts as tts_mod

    # Provide a dummy edge_tts module so the import check succeeds offline
    monkeypatch.setitem(sys.modules, "edge_tts", types.ModuleType("edge_tts"))

    # Pre-populate cached MP3 files matching the exact hash scheme
    items = [{"key": "word_kot", "text": "кот"}, {"key": "word_dom", "text": "дом"}]
    expected = {}
    for item in items:
        sig = hashlib.sha256(
            f"{tts_mod.DEFAULT_RU_VOICE}|-10%|{item['text']}".encode("utf-8")
        ).hexdigest()[:8]
        p = tmp_path / f"{item['key']}_{sig}.mp3"
        p.write_bytes(b"ID3-fake-mp3")
        expected[item["key"]] = p

    # All cached -> must return immediately without calling asyncio.run
    def fail_if_called(_coro):
        raise AssertionError("asyncio.run should not be called when all clips are cached")

    monkeypatch.setattr(tts_mod.asyncio, "run", fail_if_called)
    result = tts_mod.generate_tts_batch(items, tmp_path)
    assert result == expected


def test_tts_batch_recovers_transient_1006_across_rounds(tmp_path, monkeypatch):
    import sys
    import types
    from pathlib import Path
    import anki_common.tts as tts_mod

    attempts = {}
    max_retries_seen = []

    class FakeCommunicate:
        def __init__(self, text, *, voice="", rate="", max_retries=2):
            self.text = text
            max_retries_seen.append(max_retries)

        async def save(self, audio_fname):
            n = attempts.get(self.text, 0) + 1
            attempts[self.text] = n
            # Simulate cold multi-word phrases dropping twice before succeeding
            if " " in self.text and n < 3:
                raise RuntimeError("ConnectionClosedBeforeAudio: close code 1006")
            Path(audio_fname).write_bytes(b"ID3-audio")

    fake_mod = types.ModuleType("edge_tts")
    fake_mod.Communicate = FakeCommunicate
    monkeypatch.setitem(sys.modules, "edge_tts", fake_mod)

    logs = []
    items = [
        {"key": "word_kot", "text": "кот"},
        {"key": "word_kot", "text": "кот"},  # duplicate item must not race on .tmp
        {"key": "word_bolit_golova", "text": "болит голова"},
        {"key": "word_mne_zharko", "text": "мне жарко"},
    ]
    result = tts_mod.generate_tts_batch(
        items, tmp_path, max_retries=4, retry_cooldown=0, progress_callback=logs.append
    )

    assert set(result.keys()) == {"word_kot", "word_bolit_golova", "word_mne_zharko"}
    assert all(p.exists() and p.stat().st_size > 0 for p in result.values())
    assert attempts["кот"] == 1  # deduplicated
    assert attempts["болит голова"] == 3
    assert attempts["мне жарко"] == 3
    assert all(mr == 0 for mr in max_retries_seen)  # internal edge-tts retries disabled
    assert not any("Warning:" in m for m in logs)
    assert any("Retrying 2 clip(s)" in m for m in logs)


def test_tts_batch_reports_error_reason_and_cleans_tmp_on_failure(tmp_path, monkeypatch):
    import sys
    import types
    from pathlib import Path
    import anki_common.tts as tts_mod

    class FailingCommunicate:
        def __init__(self, text, *, voice="", rate=""):
            self.text = text

        async def save(self, audio_fname):
            if self.text == "пусто":
                # Write an empty file without raising to test 0-byte cleanup
                Path(audio_fname).write_bytes(b"")
                return
            raise ConnectionError("[Errno 11001] [/yellow] getaddrinfo failed")

    fake_mod = types.ModuleType("edge_tts")
    fake_mod.Communicate = FailingCommunicate
    monkeypatch.setitem(sys.modules, "edge_tts", fake_mod)

    logs = []
    items = [
        {"key": "word_err", "text": "ошибка"},
        {"key": "word_empty", "text": "пусто"},
    ]
    result = tts_mod.generate_tts_batch(
        items, tmp_path, max_retries=2, retry_cooldown=0, progress_callback=logs.append
    )

    assert result == {}
    assert list(tmp_path.glob("*.tmp")) == []
    warnings = [m for m in logs if "Warning:" in m]
    assert len(warnings) == 1
    assert "2 audio clip(s) failed after retries" in warnings[0]
    assert "ConnectionError" in warnings[0]
    # Rich markup tags inside exception messages must be escaped so Console.print is safe
    from rich.text import Text

    rendered = Text.from_markup(warnings[0]).plain
    assert "[Errno 11001] [/yellow] getaddrinfo failed" in rendered


def test_english_c1_audio_keys_collision_free_and_apkg_embeds_sound(tmp_path, monkeypatch):
    import json
    import sys
    import types
    import zipfile
    from pathlib import Path
    import anki_common.tts as tts_mod
    from english_anki.config import CARD2_QFMT, FIELDS
    from english_anki.deck_builder import _safe_audio_key, build_apkg, build_note_data
    from english_anki.generator import _dict_to_card
    from english_anki.normalizer import normalize_english
    from english_anki.wordlists import get_all_lists

    # Every unique normalized entry across all built-in lists must get a distinct audio key
    norm_words = {
        normalize_english(w)
        for lst in get_all_lists().values()
        for w, _ in lst
    }
    audio_keys = {_safe_audio_key(nw) for nw in norm_words}
    assert len(audio_keys) == len(norm_words)
    assert _safe_audio_key("rip off") != _safe_audio_key("rip-off")

    # Recall front must not show {{Word}} (so headword audio never spoils Recall cards)
    assert "{{Word}}" not in CARD2_QFMT
    assert FIELDS == ["Word", "Definition", "Example", "Collocations", "Synonyms", "Register"]

    # Build a 2-card Thai C1 APKG with mocked edge-tts and verify [sound:...] + media archive
    class FakeCommunicate:
        def __init__(self, text, *, voice="", rate="", max_retries=2):
            self.text = text
            self.voice = voice

        async def save(self, audio_fname):
            Path(audio_fname).write_bytes(b"ID3-en-mp3")

    fake_mod = types.ModuleType("edge_tts")
    fake_mod.Communicate = FakeCommunicate
    monkeypatch.setitem(sys.modules, "edge_tts", fake_mod)

    card = _dict_to_card({
        "word": "keep one's cool",
        "definition_th": "ควบคุมอารมณ์ได้",
        "definition_en": "stay calm under pressure",
        "pronunciation": "/kiːp wʌnz kuːl/",
        "part_of_speech": "idiom",
        "register": "neutral",
        "examples": [{"en": "She kept her cool.", "th": "เธอใจเย็นมาก", "level": "ชีวิตจริง"}],
    })
    norm = normalize_english(card.word)
    logs = []
    out_apkg = tmp_path / "thai_c1.apkg"
    audio_dir = tmp_path / "audio"

    build_apkg(
        {norm: card},
        deck_name="Eng-Thai C1",
        output_path=out_apkg,
        lang="th",
        with_audio=True,
        audio_dir=audio_dir,
        tts_voice=tts_mod.DEFAULT_EN_VOICE,
        progress_callback=logs.append,
    )

    assert any("Generating 1 English audio clips" in m for m in logs)
    mp3s = list(audio_dir.glob("*.mp3"))
    assert len(mp3s) == 1

    note_data, media = build_note_data(norm, card, {_safe_audio_key(norm): mp3s[0]})
    assert note_data["word"] == f"keep one's cool [sound:{mp3s[0].name}]"
    assert media == [mp3s[0]]

    with zipfile.ZipFile(out_apkg) as zf:
        manifest = json.loads(zf.read("media").decode("utf-8"))
        assert mp3s[0].name in manifest.values()


def test_english_c1_import_lists_supports_all_categories(tmp_path):
    from click.testing import CliRunner
    from english_anki.cli import cli
    from english_anki.wordlists import get_all_lists

    runner = CliRunner()
    db_path = tmp_path / "words.sq3"
    for cat in ("travel", "discourse", "parenting"):
        res = runner.invoke(cli, ["import-lists", "-c", cat, "--db", str(db_path)])
        assert res.exit_code == 0, res.output

    res_all = runner.invoke(cli, ["import-lists", "--db", str(db_path)])
    assert res_all.exit_code == 0, res_all.output
    assert set(get_all_lists().keys()) >= {"travel", "discourse", "awl", "phrasal", "idiom"}


def test_english_c1_wordlists_have_no_duplicates_and_db_prunes_removed(tmp_path):
    from english_anki.normalizer import normalize_english
    from english_anki.word_db import SKIPPED, WordDB
    from english_anki.wordlists import get_all_lists

    all_entries = [normalize_english(w) for lst in get_all_lists().values() for w, _ in lst]
    assert len(all_entries) == len(set(all_entries)), "Duplicate normalized entries in wordlists.py"

    db_path = tmp_path / "w.sq3"
    with WordDB(db_path) as wdb:
        wdb.import_list([("ubiquitous", "everywhere"), ("401k", "old us item")], "awl")
        wdb.add_user_word("bespoke")
        pruned = wdb.prune_builtins(["ubiquitous"])
        assert pruned == 1
        assert [r["word"] for r in wdb.get_all()] == ["ubiquitous", "bespoke"]

        wdb.mark_processed("bespoke", SKIPPED, "test skip")
        assert [r["word"] for r in wdb.get_all()] == ["ubiquitous"]
