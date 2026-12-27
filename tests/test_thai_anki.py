"""Offline unit and integration tests for `thai_anki` and Thai `anki_common.tts` extensions."""
from __future__ import annotations

import hashlib
import json
import sys
import types
import zipfile
from pathlib import Path

import pytest

from thai_anki.card_cache import ThaiCardCache
from thai_anki.config import DEFAULT_DECK_NAME, DEFAULT_MODEL, GRAMMAR_FIELDS, SCRIPT_FIELDS, STAGES, VOCAB_FIELDS
from thai_anki.deck_builder import (
    build_apkg,
    build_grammar_note_fields,
    build_interleaved_curriculum,
    build_script_note_fields,
    build_vocab_note_fields,
)
from thai_anki.freq_db import ThaiWordDB
from thai_anki.generator import prompt_fingerprint, validate_script_card, validate_vocab_card
from thai_anki.grammar_presets import get_grammar_cards
from thai_anki.lexicon_data import get_builtin_lexicon
from thai_anki.phonetics import (
    ALL_CONSONANTS,
    HIGH_CONSONANTS,
    LOW_CONSONANTS,
    MID_CONSONANTS,
    STAGE1_CHARS,
    STAGE2_CHARS,
    STAGE3_CHARS,
    STAGE4_CHARS,
    STAGE5_CHARS,
    analyze_thai,
    calculate_tone,
    compute_min_script_stage,
    detect_r_rules,
    select_tts_voice,
)
from thai_anki.phrases import get_phrases
from thai_anki.script_data import CONSONANT_ITEMS, STAGE0_EAR_ITEMS, get_script_items


def test_all_44_thai_consonants_classified_and_covered():
    assert len(MID_CONSONANTS) == 9
    assert len(HIGH_CONSONANTS) == 11
    assert len(LOW_CONSONANTS) == 24
    assert len(ALL_CONSONANTS) == 44
    assert not (MID_CONSONANTS & HIGH_CONSONANTS)
    assert not (MID_CONSONANTS & LOW_CONSONANTS)
    assert not (HIGH_CONSONANTS & LOW_CONSONANTS)

    # Every single one of the 44 consonants appears in CONSONANT_ITEMS across Stages 1,2,3,5
    covered_chars = set()
    for item in CONSONANT_ITEMS:
        for ch in item.glyph:
            if ch in ALL_CONSONANTS:
                covered_chars.add(ch)
        assert item.tts_text, f"Missing carrier TTS text on {item.key}"
    assert covered_chars == ALL_CONSONANTS


def test_tone_state_machine_all_classes_and_marks():
    # Mid class: 1-to-1 live tone marks
    assert calculate_tone("mid", "live") == "mid"
    assert calculate_tone("mid", "live", tone_mark="่") == "low"
    assert calculate_tone("mid", "live", tone_mark="้") == "falling"
    assert calculate_tone("mid", "live", tone_mark="๊") == "high"
    assert calculate_tone("mid", "live", tone_mark="๋") == "rising"
    assert calculate_tone("mid", "dead", "short") == "low"
    assert calculate_tone("mid", "dead", "long") == "low"

    # High class
    assert calculate_tone("high", "live") == "rising"
    assert calculate_tone("high", "live", tone_mark="่") == "low"
    assert calculate_tone("high", "live", tone_mark="้") == "falling"
    assert calculate_tone("high", "dead", "short") == "low"
    assert calculate_tone("high", "dead", "long") == "low"

    # Low class (+1 shift on tone marks; short vs long split on dead syllables!)
    assert calculate_tone("low", "live") == "mid"
    assert calculate_tone("low", "live", tone_mark="่") == "falling"  # แม่
    assert calculate_tone("low", "live", tone_mark="้") == "high"     # น้ำ
    assert calculate_tone("low", "dead", "short") == "high"           # รัก, นัด
    assert calculate_tone("low", "dead", "long") == "falling"         # มาก, พูด


def test_all_7_ro_ruea_exception_rules_detected():
    assert any(r.rule_id == "thr_to_s" for r in detect_r_rules("ไม่ทราบครับ"))
    assert any(r.rule_id == "thr_to_s" for r in detect_r_rules("ทราย"))
    # Split syllable ทรมาน must NOT be misclassified as ทร -> /s/
    assert not any(r.rule_id == "thr_to_s" for r in detect_r_rules("ทรมาน"))

    assert any(r.rule_id == "silent_r_cluster" for r in detect_r_rules("จริงๆ"))
    assert any(r.rule_id == "silent_r_cluster" for r in detect_r_rules("เสร็จแล้ว"))
    assert any(r.rule_id == "hidden_a_sr" for r in detect_r_rules("สรุป"))
    assert any(r.rule_id == "ro_han" for r in detect_r_rules("ธรรมดา"))
    assert any(r.rule_id == "ro_han" for r in detect_r_rules("ภรรยา"))
    assert any(r.rule_id == "final_r_as_n" for r in detect_r_rules("อาหาร"))
    assert any(r.rule_id == "karan_r" for r in detect_r_rules("เบียร์"))
    assert any(r.rule_id == "vocalic_rue" for r in detect_r_rules("ภาษาอังกฤษ"))
    assert any(r.rule_id == "true_r_cluster" for r in detect_r_rules("พริก"))
    assert any(r.rule_id == "silent_trailing_r" for r in detect_r_rules("บัตรคิว"))


def test_speaker_gender_voice_selection_and_80_20_phrase_balance():
    from anki_common.tts import DEFAULT_TH_FEMALE_VOICE, DEFAULT_TH_MALE_VOICE

    assert select_tts_voice("ขอบคุณครับ") == DEFAULT_TH_MALE_VOICE
    assert select_tts_voice("ไม่มีค่ะ") == DEFAULT_TH_FEMALE_VOICE
    assert select_tts_voice("เอาอะไรดีคะ") == DEFAULT_TH_FEMALE_VOICE
    assert select_tts_voice("ห้องน้ำ", speaker_gender="female") == DEFAULT_TH_FEMALE_VOICE
    assert select_tts_voice("ห้องน้ำ") == DEFAULT_TH_MALE_VOICE

    phrases = get_phrases()
    male_cnt = sum(1 for p in phrases if p.speaker == "male")
    male_ratio = male_cnt / len(phrases)
    assert 0.72 <= male_ratio <= 0.88, f"Expected ~80% male bias, got {male_ratio:.1%}"


def test_strict_script_stage_gating_in_seeded_db(tmp_path):
    db_path = tmp_path / "thai_words.sq3"
    with ThaiWordDB(db_path) as wdb:
        res = wdb.seed_builtin()
        assert res["vocab_upserted"] >= 300
        assert res["phrases_upserted"] >= 80

        # Critical invariant: in Stages 1..5, ZERO entries may contain an untaught Thai character!
        stage_char_sets = {
            1: STAGE1_CHARS,
            2: STAGE2_CHARS,
            3: STAGE3_CHARS,
            4: STAGE4_CHARS,
            5: STAGE5_CHARS,
        }
        for st in (1, 2, 3, 4, 5):
            recs = wdb.query_entries(stages=[st])
            assert len(recs) > 0, f"Stage {st} should have decodable vocabulary"
            allowed = stage_char_sets[st]
            for r in recs:
                assert r.min_script_stage <= r.stage, f"{r.thai} has min_script_stage={r.min_script_stage} > stage={r.stage}"
                thai_glyphs = {c for c in r.thai if "\u0e01" <= c <= "\u0e5b"}
                untaught = thai_glyphs - allowed
                assert not untaught, f"Stage {st} item {r.thai!r} contains untaught chars {untaught}"

        # Verify A1 items have recall_flag=1 (3 cards) and A2 items have recall_flag=0 (2 cards)
        a1_recs = wdb.query_entries(level="A1")
        a2_only = wdb.query_entries(level="A2_ONLY")
        assert all(r.recall_flag == 1 for r in a1_recs)
        assert all(r.recall_flag == 0 for r in a2_only)


def test_cache_fingerprints_and_card_validation(tmp_path):
    assert DEFAULT_MODEL == "claude-opus-5-5"

    good_card = {
        "key": "vocab:จริง",
        "thai": "จริง",
        "kham_aan": "จิง",
        "ipa": "/tɕiŋ˧/",
        "syllables": [{"th": "จริง", "paiboon": "ching", "ru": "чиŋ", "tone": "mid", "tone_why": "средн. кл. + живой"}],
        "russian": "правда, настоящий",
        "pos_ru": "прил.",
        "register": "нейтр.",
        "classifier": "",
        "components_ru": "корень จริง (немая ร)",
        "mnemonic_ru": "ДЖИНГ — звенит чистая правда",
        "russian_trap": "Не произносите ร после จ!",
        "street_spoken": "",
        "examples": [
            {"th": "จริงเหรอครับ", "phon_ru": "чиŋ˧ рёё˨˩˦ кʰрап˦˥", "ru": "Правда, что ли?", "speaker": "male"},
            {"th": "เรื่องจริงค่ะ", "phon_ru": "рыаŋ˥˩ чиŋ˧ кʰа˥˩", "ru": "Это чистая правда.", "speaker": "female"},
        ],
    }
    assert validate_vocab_card(good_card, expected_thai="จริง") is None
    bad_tone = {**good_card, "syllables": [{"th": "จริง", "ru": "чиŋ", "tone": "super_high"}]}
    assert "invalid tone" in (validate_vocab_card(bad_tone) or "")

    cache_path = tmp_path / "cache.sq3"
    sha = prompt_fingerprint("vocab")
    with ThaiCardCache(cache_path) as cache:
        miss, out = cache.freshness(["vocab:จริง", "vocab:น้ำ"], DEFAULT_MODEL, sha)
        assert miss == ["vocab:จริง", "vocab:น้ำ"]
        assert out == []

        cache.store("vocab:จริง", "vocab", "จริง", good_card, model=DEFAULT_MODEL, prompt_sha=sha)
        cache.store("vocab:น้ำ", "vocab", "น้ำ", good_card, model="claude-sonnet-5-5", prompt_sha="oldsha")

        miss2, out2 = cache.freshness(["vocab:จริง", "vocab:น้ำ"], DEFAULT_MODEL, sha)
        assert miss2 == []
        assert out2 == ["vocab:น้ำ"]


def test_per_item_voice_tts_and_apkg_smoke_build(tmp_path, monkeypatch):
    import anki_common.svg_renderer as svg_mod
    import anki_common.tts as tts_mod

    synth_calls = []

    class FakeCommunicate:
        def __init__(self, text, *, voice="", rate="", max_retries=0):
            synth_calls.append((text, voice, rate))

        async def save(self, audio_fname):
            Path(audio_fname).write_bytes(b"ID3-thai-mp3")

    fake_edge = types.ModuleType("edge_tts")
    fake_edge.Communicate = FakeCommunicate
    monkeypatch.setitem(sys.modules, "edge_tts", fake_edge)

    def fake_render_svgs_batch(items, output_dir, **kwargs):
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        res = {}
        for it in items:
            p = out / f"{it['key']}.png"
            p.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            res[it["key"]] = p
        return res

    monkeypatch.setattr(svg_mod, "render_svgs_batch", fake_render_svgs_batch)

    db_path = tmp_path / "thai_words.sq3"
    with ThaiWordDB(db_path) as wdb:
        wdb.seed_builtin()
        s0_scripts = STAGE0_EAR_ITEMS[:2]
        s2_gram = get_grammar_cards([2])[:2]
        s2_words = wdb.query_entries(stages=[2])[:4]

    units = build_interleaved_curriculum(s0_scripts, s2_gram, s2_words)
    assert len(units) == 8

    out_apkg = tmp_path / "thai_smoke.apkg"
    build_apkg(
        units,
        cached_cards={},
        deck_name=DEFAULT_DECK_NAME,
        output_path=out_apkg,
        with_audio=True,
        audio_dir=tmp_path / "audio",
        image_dir=tmp_path / "images",
    )

    assert out_apkg.exists() and out_apkg.stat().st_size > 0
    # Both male (NiwatNeural) and female (PremwadeeNeural) voices must have been invoked!
    voices_used = {v for _, v, _ in synth_calls}
    assert tts_mod.DEFAULT_TH_MALE_VOICE in voices_used
    assert tts_mod.DEFAULT_TH_FEMALE_VOICE in voices_used

    with zipfile.ZipFile(out_apkg) as zf:
        manifest = json.loads(zf.read("media").decode("utf-8"))
        assert any(name.endswith(".mp3") for name in manifest.values())
        assert any(name.endswith(".png") for name in manifest.values())


def test_agy_provider_envelope_stdin_and_fatal_errors(tmp_path, monkeypatch):
    import subprocess
    import anki_common.llm_providers as prov_mod

    # 1. Envelope parsing & fatal auth/quota error detection
    ok_env = json.dumps({"status": "SUCCESS", "response": '[{"key": "vocab:ดี", "ok": true}]'})
    assert json.loads(prov_mod._parse_agy_stdout(ok_env)) == [{"key": "vocab:ดี", "ok": True}]

    dict_env = json.dumps({"status": "SUCCESS", "response": [{"key": "vocab:ดู"}]})
    assert json.loads(prov_mod._parse_agy_stdout(dict_env)) == [{"key": "vocab:ดู"}]

    auth_env = json.dumps({"status": "ERROR", "error": "User not signed in to Antigravity"})
    with pytest.raises(prov_mod.ProviderFatalError, match="not signed in"):
        prov_mod._parse_agy_stdout(auth_env)

    # 2. Subprocess call passes full prompt directly via `-p <full_prompt>` in an isolated empty cwd
    captured = {}
    fake_agy = tmp_path / "agy.exe"
    fake_agy.write_bytes(b"MZ")

    def fake_run(cmd, *, stdin=None, cwd=None, **kwargs):
        captured["cmd"] = cmd
        captured["stdin"] = stdin
        captured["cwd_files"] = list(Path(cwd).iterdir()) if cwd else ["non-empty"]
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({"status": "SUCCESS", "response": '[{"thai": "ดี"}]'}),
            stderr="",
        )

    monkeypatch.setattr(prov_mod.subprocess, "run", fake_run)
    out = prov_mod.call_agy_text("PROMPT_PAYLOAD_РУС_ไทย", model="gemini-4-neon@high", agy_bin=str(fake_agy))
    assert json.loads(out) == [{"thai": "ดี"}]
    assert "--output-format" in captured["cmd"] and "json" in captured["cmd"]
    assert "--model" in captured["cmd"] and "gemini-4-neon" in captured["cmd"]
    assert "--effort" in captured["cmd"] and "high" in captured["cmd"]
    p_idx = captured["cmd"].index("-p")
    assert "PROMPT_PAYLOAD_РУС_ไทย" in captured["cmd"][p_idx + 1]
    assert captured["stdin"] == subprocess.DEVNULL
    assert captured["cwd_files"] == []


def test_gemini_provider_thinking_blocks_and_model_guard():
    from anki_common.json_utils import TruncatedResponseError
    import anki_common.llm_providers as prov_mod

    # Cross-provider model guard prevents sending a claude-* model to Gemini REST
    with pytest.raises(prov_mod.ProviderFatalError, match="Anthropic Claude model"):
        prov_mod.resolve_provider_model("gemini", "claude-opus-5-5")
    with pytest.raises(prov_mod.ProviderFatalError, match="Gemini model"):
        prov_mod.resolve_provider_model("anthropic", "gemini-4-carbon")

    # `agy` accepts BOTH Gemini and Claude partner models!
    assert prov_mod.resolve_provider_model("agy", "claude-opus-5-5") == (
        "agy", "claude-opus-5-5", "agy:claude-opus-5-5",
    )
    assert prov_mod.resolve_provider_model("agy", "gemini-4-carbon") == (
        "agy", "gemini-4-carbon", "agy:gemini-4-carbon",
    )

    # Thinking blocks (`"thought": True`) on Gemini 3/4 responses must be skipped
    gemini_payload = {
        "candidates": [
            {
                "finishReason": "STOP",
                "content": {
                    "parts": [
                        {"thought": True, "text": "Let me analyze the Thai tones first..."},
                        {"text": '[{"thai": "น้ำ", "russian": "вода"}]'},
                    ]
                },
            }
        ]
    }
    assert prov_mod._extract_gemini_response_text(gemini_payload) == '[{"thai": "น้ำ", "russian": "вода"}]'

    # Truncation and safety block detection
    with pytest.raises(TruncatedResponseError):
        prov_mod._extract_gemini_response_text({"candidates": [{"finishReason": "MAX_TOKENS"}]})
    with pytest.raises(prov_mod.ProviderOutputBlockedError):
        prov_mod._extract_gemini_response_text({"candidates": [{"finishReason": "SAFETY"}]})


def test_multi_provider_partial_batch_rescue_and_caching(tmp_path, monkeypatch):
    import thai_anki.generator as gen_mod

    db_path = tmp_path / "w.sq3"
    cache_path = tmp_path / "c.sq3"
    with ThaiWordDB(db_path) as wdb:
        wdb.seed_builtin()
        recs = wdb.query_entries(stages=[1])[:2]

    assert len(recs) == 2
    r1, r2 = recs[0], recs[1]
    calls = []

    def _mk_card(rec):
        return {
            "key": rec.key,
            "thai": rec.thai,
            "russian": rec.russian_seed or "тест",
            "syllables": [{"th": rec.thai, "ru": "дии", "tone": "mid"}],
            "examples": [
                {"th": f"{rec.thai}ครับ", "ru": "Пример 1", "speaker": "male"},
                {"th": f"{rec.thai}ค่ะ", "ru": "Пример 2", "speaker": "female"},
            ],
        }

    # Attempt 1 returns ONLY r1 (omits r2); Attempt 2 must rescue ONLY r2!
    def fake_call_provider_text(prompt, *, provider="anthropic", model=None, **kwargs):
        calls.append((provider, model, prompt))
        if len(calls) == 1:
            return json.dumps([_mk_card(r1)], ensure_ascii=False)
        assert r2.key in prompt and r1.key not in prompt
        return json.dumps([_mk_card(r2)], ensure_ascii=False)

    monkeypatch.setattr(gen_mod, "call_provider_text", fake_call_provider_text)

    with ThaiCardCache(cache_path) as cache:
        ok, failed = gen_mod.run_vocab_generation(
            [r1, r2],
            cache,
            provider="agy",
            model="gemini-4-carbon",
            workers=1,
            batch_size=2,
        )
        assert ok == 2 and failed == []
        assert len(calls) == 2
        miss, out = cache.freshness([r1.key, r2.key], "agy:gemini-4-carbon", prompt_fingerprint("vocab"))
        assert miss == [] and out == []


def test_timestamp_console_formats_strings_and_preserves_tables(monkeypatch):
    import io
    import re
    from rich.table import Table
    from anki_common.console import TimestampConsole

    monkeypatch.delenv("ANKI_NO_TIMESTAMPS", raising=False)
    buf = io.StringIO()
    c = TimestampConsole(file=buf, force_terminal=False, width=100)
    c.print("Generating 10 clips...")
    c.print()
    tbl = Table(title="Demo")
    tbl.add_column("Col")
    tbl.add_row("Val")
    c.print(tbl)

    out = buf.getvalue()
    assert re.search(r"\[\d{2}:\d{2}:\d{2}\] Generating 10 clips\.\.\.", out)
    # Table title line should NOT have a timestamp injected onto it
    assert "Demo" in out
    for line in out.splitlines():
        if "Demo" in line:
            assert not re.search(r"\[\d{2}:\d{2}:\d{2}\]", line)


def test_tts_packed_single_stream_preserves_female_voice_under_90pct_drops(tmp_path, monkeypatch):
    import anki_common.tts as tts_mod

    save_calls = []
    stream_calls = []

    # Valid 144-byte MPEG-2 Layer III 24kHz 48kbps frame header (0xFF 0xF3 0x64 0xC4 + 140 bytes)
    FAKE_MPEG_FRAME = b"\xff\xf3\x64\xc4" + (b"\x11" * 140)
    assert len(FAKE_MPEG_FRAME) == 144

    class ThrottledAdmissionCommunicate:
        _turn_counter = 0

        def __init__(
            self,
            text,
            *,
            voice="",
            rate="",
            boundary="SentenceBoundary",
            max_retries=0,
            connector=None,
            connect_timeout=6,
            receive_timeout=8,
        ):
            self.text = text
            self.voice = voice
            self.boundary = boundary

        async def save(self, audio_fname):
            # Single-clip cold connections on PremwadeeNeural drop 100% in canary!
            save_calls.append(self.voice)
            raise RuntimeError("ConnectionClosedBeforeAudio: close code 1006")

        async def stream(self):
            # Simulate 80% of cold packed admissions dropping before byte 1,
            # while every 5th connection passes admission and streams all 10 items cleanly!
            ThrottledAdmissionCommunicate._turn_counter += 1
            stream_calls.append((self.voice, self.boundary))
            if ThrottledAdmissionCommunicate._turn_counter % 5 != 0:
                raise RuntimeError("ConnectionClosedBeforeAudio: close code 1006")

            paragraphs = self.text.split("\n\n")
            cursor_frame = 2
            total_frames_needed = 2 + len(paragraphs) * 25
            yield {"type": "audio", "data": FAKE_MPEG_FRAME * total_frames_needed}

            for para in paragraphs:
                # Emit 2 WordBoundary tokens per sentence + a 6-frame silence gap
                words = para.split(" ")
                for w in words:
                    off_ticks = cursor_frame * 240_000
                    dur_ticks = 8 * 240_000
                    yield {
                        "type": "WordBoundary",
                        "offset": off_ticks,
                        "duration": dur_ticks,
                        "text": w,
                    }
                    cursor_frame += 9
                cursor_frame += 6  # inter-paragraph pause

    fake_edge = types.ModuleType("edge_tts")
    fake_edge.Communicate = ThrottledAdmissionCommunicate
    monkeypatch.setitem(sys.modules, "edge_tts", fake_edge)

    items = [
        {"key": f"fem_{i}", "text": f"สวัสดีค่ะ ประโยคที่{i}", "voice": "th-TH-PremwadeeNeural", "rate": "-5%"}
        for i in range(10)
    ]
    logs = []
    res = tts_mod.generate_tts_batch(
        items, tmp_path / "audio", voice="th-TH-PremwadeeNeural", progress_callback=logs.append
    )

    # All 10 clips MUST succeed using genuine PremwadeeNeural (exact Premwadee sig filenames!)
    assert len(res) == 10
    for i, item in enumerate(items):
        p = res[item["key"]]
        expected_sig = tts_mod._clip_sig("th-TH-PremwadeeNeural", "-5%", item["text"])
        assert p.name == f"fem_{i}_{expected_sig}.mp3"
        raw = p.read_bytes()
        assert len(raw) > 0 and len(raw) % 144 == 0
        assert raw[:2] == b"\xff\xf3"

    assert any("packing 10 clips into 1 multi-clip stream" in m for m in logs)
    assert all(v == "th-TH-PremwadeeNeural" for v, _ in stream_calls)

    # Second run must hit 100% disk cache with zero new save or stream calls
    save_calls.clear()
    stream_calls.clear()
    res2 = tts_mod.generate_tts_batch(items, tmp_path / "audio", voice="th-TH-PremwadeeNeural")
    assert len(res2) == 10
    assert save_calls == [] and stream_calls == []


def test_tts_partition_dp_handles_thai_mai_yamok_paiyan_noi_and_pause_ties():
    import anki_common.tts as tts_mod

    FAKE_MPEG_FRAME = b"\xff\xf3\x64\xc4" + (b"\x22" * 140)
    texts = [
        "ปูม้าสดๆ ค่ะ",
        "เดี๋ยวนิติฯ จะส่งช่างไฟนะคะ",
        "สวัสดีค่ะ",
        "ค่ะ ได้เลยค่ะ",
    ]
    # Simulate Azure WordBoundary behavior:
    # - Item 0 ("ปูม้าสดๆ ค่ะ"): expands "สดๆ" into two "สด" tokens + "ค่ะ"
    # - Item 1 ("เดี๋ยวนิติฯ ..."): expands "นิติฯ" into "นิติบุคคล"
    # - Item 2 ("สวัสดีค่ะ") ends with "ค่ะ" & Item 3 ("ค่ะ ได้เลยค่ะ") starts with "ค่ะ", separated by a 480ms pause
    F = 240_000  # 1 frame = 24ms = 240,000 ticks
    word_events = [
        # Item 0: frames 2..18
        (2 * F, 6 * F, "ปูม้า"),
        (6 * F, 10 * F, "สด"),
        (10 * F, 14 * F, "สด"),
        (14 * F, 18 * F, "ค่ะ"),
        # (20-frame paragraph silence 18..38)
        # Item 1: frames 38..66
        (38 * F, 43 * F, "เดี๋ยว"),
        (43 * F, 52 * F, "นิติบุคคล"),
        (52 * F, 55 * F, "จะ"),
        (55 * F, 62 * F, "ส่งช่างไฟ"),
        (62 * F, 66 * F, "นะคะ"),
        # (20-frame paragraph silence 66..86)
        # Item 2: frames 86..98
        (86 * F, 93 * F, "สวัสดี"),
        (93 * F, 98 * F, "ค่ะ"),
        # (20-frame paragraph silence 98..118 — tie-breaker between consecutive "ค่ะ" tokens!)
        # Item 3: frames 118..134
        (118 * F, 123 * F, "ค่ะ"),
        (123 * F, 130 * F, "ได้เลย"),
        (130 * F, 134 * F, "ค่ะ"),
    ]
    spans = tts_mod._align_items_to_word_events(word_events, texts)
    assert spans == [
        (2 * F, 18 * F),
        (38 * F, 66 * F),
        (86 * F, 98 * F),
        (118 * F, 134 * F),
    ]

    audio_bytes = FAKE_MPEG_FRAME * 150
    sliced = tts_mod._slice_packed_cbr_mp3(audio_bytes, word_events, texts)
    assert set(sliced.keys()) == {0, 1, 2, 3}
    for clip in sliced.values():
        assert len(clip) % 144 == 0 and clip[:2] == b"\xff\xf3"



