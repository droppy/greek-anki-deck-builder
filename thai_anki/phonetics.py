"""Deterministic Thai orthography, tone state machine, ร-rule detector, and G2P bridge.

Provides 100% offline pure-Python orthographic analysis (consonant classes,
tone computation, script-stage unlock gating, all 7 ร ro-ruea exception rules,
and speaker-gender TTS voice selection), plus optional PyThaiNLP/TLTK IPA
enrichment when the `[thai]` extras are installed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from anki_common.tts import DEFAULT_TH_FEMALE_VOICE, DEFAULT_TH_MALE_VOICE

# ── Consonant classes (all 44 Thai consonants) ────────────────────────
MID_CONSONANTS: Set[str] = set("กจฎฏดตบปอ")  # 9
HIGH_CONSONANTS: Set[str] = set("ขฃฉฐถผฝศษสห")  # 11
LOW_UNPAIRED_SONORANTS: Set[str] = set("งญณนมยรลฬว")  # 10
LOW_PAIRED_CONSONANTS: Set[str] = set("คฅฆชซฌฑฒทธพฟภฮ")  # 14
LOW_CONSONANTS: Set[str] = LOW_UNPAIRED_SONORANTS | LOW_PAIRED_CONSONANTS  # 24
ALL_CONSONANTS: Set[str] = MID_CONSONANTS | HIGH_CONSONANTS | LOW_CONSONANTS  # 44

# ── Script unlock stages (Stages 1..5) ────────────────────────────────
STAGE1_CHARS: Set[str] = (
    set("กจดตบปอ")  # 7 everyday mid consonants
    | set("าีูโเแื")  # 8 core long vowel glyphs (-า -ี -ู โ- เ- แ- -อ -ือ)
    | set("่้๊๋")  # 4 tone marks
)

STAGE2_CHARS: Set[str] = (
    STAGE1_CHARS
    | set("งนมยรลว")  # 7 core sonorants
    | set("ห")  # leading ห (ห นำ) + /h/
    | set("ะัิึุ็ำใไ")  # short vowels + mai taikhu + 4 special live vowels
)

STAGE3_CHARS: Set[str] = (
    STAGE2_CHARS
    | set("ขฉถผฝส")  # 6 core paired high consonants (ห already in Stage 2)
    | set("คชซทพฟฮ")  # 7 core paired low consonants
)

STAGE4_CHARS: Set[str] = (
    STAGE3_CHARS
    | set("์ๆฤฦๅ")  # karan, mai yamok, vocalic rue/lue
)

STAGE5_CHARS: Set[str] = (
    STAGE4_CHARS
    | set("ฎฏ")  # remaining mid
    | set("ฃฐศษ")  # remaining high
    | set("ฅฆฌญณฑฒธภฬ")  # remaining low
    | set("๐๑๒๓๔๕๖๗๘๙")  # Thai digits
)

TONE_MARKS: Dict[str, str] = {
    "\u0e48": "mai_ek",       # ่
    "\u0e49": "mai_tho",      # ้
    "\u0e4a": "mai_tri",      # ๊
    "\u0e4b": "mai_chattawa", # ๋
}

# Tone metadata used across prompts, HTML badges, and validation
TONE_INFO: Dict[str, dict] = {
    "mid": {
        "code": "M",
        "ipa": "˧",
        "ru": "средний",
        "icon": "━",
        "color": "#607D8B",
        "pitch_num": "33",
    },
    "low": {
        "code": "L",
        "ipa": "˨˩",
        "ru": "низкий",
        "icon": "▁",
        "color": "#1E88E5",
        "pitch_num": "21",
    },
    "falling": {
        "code": "F",
        "ipa": "˥˩",
        "ru": "падающий",
        "icon": "╲",
        "color": "#E53935",
        "pitch_num": "51",
    },
    "high": {
        "code": "H",
        "ipa": "˦˥",
        "ru": "высокий",
        "icon": "╱",
        "color": "#FB8C00",
        "pitch_num": "45",
    },
    "rising": {
        "code": "R",
        "ipa": "˨˩˦",
        "ru": "восходящий",
        "icon": "∨",
        "color": "#00897B",
        "pitch_num": "214",
    },
}

# Final-consonant families (8 แม่สะกด)
FINAL_FAMILIES: Dict[str, Tuple[str, str, str]] = {
    # char -> (family_thai, final_ipa, live_or_dead)
    **{c: ("แม่กง", "-ŋ", "live") for c in "ง"},
    **{c: ("แม่กม", "-m", "live") for c in "ม"},
    **{c: ("แม่เกย", "-j", "live") for c in "ย"},
    **{c: ("แม่เกอว", "-w", "live") for c in "ว"},
    **{c: ("แม่กน", "-n", "live") for c in "นณญรลฬ"},
    **{c: ("แม่กก", "-k̚", "dead") for c in "กขคฆ"},
    **{c: ("แม่กบ", "-p̚", "dead") for c in "บปพฟภ"},
    **{c: ("แม่กด", "-t̚", "dead") for c in "ดจชซฎฏฐฑฒตถทธศษส"},
}

# ── Verified lexical sets for tricky ร (ro ruea) exceptions ───────────
# False cluster ทร -> /s/ roots (prevents misflagging split-syllable ท-ร like ทรมาน)
THR_AS_S_ROOTS: Tuple[str, ...] = (
    "ทราบ", "ทราย", "ทรัพย์", "ทรง", "ทรุด", "โทรม", "แทรก", "ทรวง",
    "ทราม", "พุทรา", "อินทรี", "อินทรีย์", "ฉะเชิงเทรา", "นนทบุรี", "มัทรี",
)

# Silent ร in false clusters จร-, ศร-, สร-, ซร-
SILENT_R_CLUSTER_ROOTS: Tuple[str, ...] = (
    "จริง", "สร้าง", "เสร็จ", "เศร้า", "ศรี", "ศรัทธา", "เศรษฐี", "เศรษฐกิจ",
    "สระ", "สรง", "สร้อย", "เสริม", "เสริฟ", "ปราศรัย", "อาศรม", "ไซร้",
)

# Words where สร- inserts a hidden short /a/ rather than silencing ร
HIDDEN_A_SR_ROOTS: Tuple[str, ...] = (
    "สรุป", "สระบุร", "สระบุรี", "สรีระ",
)

_KARAN_R_RE = re.compile(r"[ก-ฮ]?ร\u0e4c")
_TRUE_R_CLUSTER_RE = re.compile(r"(?:^|[^ก-ฮ])([กขคตปพ]ร)(?=[ะ-ูเ-ไ็่-๋ก-ฮ])")
_FINAL_R_RE = re.compile(r"[ะาิีึืุูเแโใไัอ][่้๊๋]?ร(?:$|(?=[ก-ฮเแโใไ\s]))")


@dataclass(frozen=True)
class RRuleMatch:
    """A detected ร (ro ruea) pronunciation rule/exception in a Thai word or phrase."""

    rule_id: str
    badge_ru: str
    detail_ru: str


@dataclass
class PhoneticAnalysis:
    """Deterministic orthographic & G2P summary for a Thai entry."""

    thai: str
    min_script_stage: int
    consonant_classes_used: List[str]
    tone_marks_used: List[str]
    r_rules: List[RRuleMatch] = field(default_factory=list)
    g2p_ipa: str = ""
    syllables_hint: List[str] = field(default_factory=list)

    def to_prompt_context(self) -> str:
        """Render deterministic constraints for injection into Claude prompts."""
        lines = [f"Thai: {self.thai}", f"Min script stage: {self.min_script_stage}"]
        if self.g2p_ipa:
            lines.append(f"Verified G2P IPA: {self.g2p_ipa}")
        if self.syllables_hint:
            lines.append(f"Syllable segmentation: {' - '.join(self.syllables_hint)}")
        if self.r_rules:
            rules_str = "; ".join(f"{r.badge_ru} ({r.detail_ru})" for r in self.r_rules)
            lines.append(f"Detected ร exceptions (MUST mention in notes/phonetics): {rules_str}")
        return " | ".join(lines)


def get_consonant_class(ch: str) -> str:
    """Return 'mid', 'high', or 'low' for a Thai consonant, else raises ValueError."""
    if ch in MID_CONSONANTS:
        return "mid"
    if ch in HIGH_CONSONANTS:
        return "high"
    if ch in LOW_CONSONANTS:
        return "low"
    raise ValueError(f"Not a Thai consonant: {ch!r}")


def calculate_tone(
    consonant_class: str,
    syllable_type: str,
    vowel_length: str = "long",
    tone_mark: str = "",
) -> str:
    """Deterministic Central Thai orthographic tone state machine.

    Args:
        consonant_class: 'mid', 'high', or 'low' (effective class after ห นำ / อ นำ).
        syllable_type: 'live' (คำเป็น) or 'dead' (คำตาย).
        vowel_length: 'short' or 'long' (matters for unmarked low-class dead syllables).
        tone_mark: '', '่'/'mai_ek', '้'/'mai_tho', '๊'/'mai_tri', or '๋'/'mai_chattawa'.

    Returns:
        One of: 'mid', 'low', 'falling', 'high', 'rising'.
    """
    c_cls = consonant_class.strip().lower()
    s_type = syllable_type.strip().lower()
    v_len = vowel_length.strip().lower()
    tm = TONE_MARKS.get(tone_mark, tone_mark.strip().lower())

    if c_cls not in ("mid", "high", "low"):
        raise ValueError(f"Invalid consonant_class: {consonant_class!r}")
    if s_type not in ("live", "dead"):
        raise ValueError(f"Invalid syllable_type: {syllable_type!r}")
    if v_len not in ("short", "long"):
        raise ValueError(f"Invalid vowel_length: {vowel_length!r}")

    # 1. Explicit tone mark overrides live/dead rules
    if tm:
        if tm == "mai_ek":
            return "falling" if c_cls == "low" else "low"
        if tm == "mai_tho":
            return "high" if c_cls == "low" else "falling"
        if tm == "mai_tri":
            return "high"
        if tm == "mai_chattawa":
            return "rising"
        raise ValueError(f"Invalid tone_mark: {tone_mark!r}")

    # 2. Unmarked syllables
    if s_type == "live":
        return "rising" if c_cls == "high" else "mid"

    # Dead syllable (คำตาย)
    if c_cls in ("mid", "high"):
        return "low"
    # Low-class dead syllable depends on vowel length!
    return "high" if v_len == "short" else "falling"


def compute_min_script_stage(thai_text: str) -> int:
    """Compute the earliest curriculum stage (1..5) where every Thai glyph is unlocked."""
    thai_chars = [
        ch for ch in thai_text
        if "\u0e01" <= ch <= "\u0e5b"
    ]
    if not thai_chars:
        return 1

    # Check if text contains ร-cluster/special rules that require Stage 4
    r_rules = detect_r_rules(thai_text)
    has_stage4_r_rule = any(
        r.rule_id in ("thr_to_s", "silent_r_cluster", "ro_han", "karan_r", "vocalic_rue", "true_r_cluster")
        for r in r_rules
    )

    stage = 1
    for ch in thai_chars:
        if ch in STAGE1_CHARS:
            ch_stage = 1
        elif ch in STAGE2_CHARS:
            ch_stage = 2
        elif ch in STAGE3_CHARS:
            ch_stage = 3
        elif ch in STAGE4_CHARS:
            ch_stage = 4
        else:
            ch_stage = 5
        if ch_stage > stage:
            stage = ch_stage

    # Diphthongs เ-ีย, เ-ือ, -ัว, เ-อ belong to Stage 3+
    if stage < 3 and (
        "ีย" in thai_text or "ือ" in thai_text and "เ" in thai_text
        or "ัว" in thai_text
    ):
        stage = 3

    if has_stage4_r_rule and stage < 4:
        stage = 4

    return stage


def detect_r_rules(thai_text: str) -> List[RRuleMatch]:
    """Detect all ร (ro ruea) & ฤ pronunciation rules present in `thai_text`."""
    text = (thai_text or "").strip()
    if not text or ("ร" not in text and "ฤ" not in text):
        return []

    matches: List[RRuleMatch] = []
    seen: Set[str] = set()

    def _add(rule_id: str, badge_ru: str, detail_ru: str) -> None:
        if rule_id not in seen:
            seen.add(rule_id)
            matches.append(RRuleMatch(rule_id=rule_id, badge_ru=badge_ru, detail_ru=detail_ru))

    # 1. Vocalic ฤ / ฤๅ
    if "ฤ" in text:
        if "อังกฤษ" in text:
            _add("vocalic_rue", "ฤ → /ri/", "В слове อังกฤษ буква ฤ читается как краткое «ри»")
        elif "ฤกษ์" in text:
            _add("vocalic_rue", "ฤ → /rɤː/", "В слове ฤกษ์ буква ฤ читается как долгое «рё»")
        else:
            _add("vocalic_rue", "ฤ → /rɯ/", "Гласная буква ฤ читается как «ры» (/rɯ/)")

    # 2. Cancelled silent ร์ (การันต์)
    if _KARAN_R_RE.search(text):
        _add("karan_r", "ร์ немая (การันต์)", "Знак ์ полностью отменяет чтение буквы ร (и соседней согласной перед ней)")

    # 3. Double รร (รหัน - ro han)
    if "รร" in text:
        if "ภรรยา" in text:
            _add("ro_han", "รร → -ан-ра-", "В ภรรยา удвоенная รร даёт слог «пхан» + слог «ра» (พัน-ระ-ยา)")
        else:
            _add("ro_han", "รร (รหัน) → -а- / -ан", "Двойная รร читается как краткий «а» перед финалью (ธรรม → тхам) или «ан» в открытом слоге")

    # 4. False cluster ทร -> /s/
    if "ทร" in text and any(root in text for root in THR_AS_S_ROOTS):
        _add("thr_to_s", "ทร → /s/ («с»)", "Ложный кластер ทร в одном слоге читается как звук «с» по правилам низкого класса")

    # 5. Silent ร in จร-, ศร-, สร-, ซร- (or hidden -a- in สรุป)
    if any(root in text for root in HIDDEN_A_SR_ROOTS):
        _add("hidden_a_sr", "สร- → са-р...", "Между ส и ร вставляется скрытый краткий гласный «а» (สรุป → са-руп)")
    elif any(root in text for root in SILENT_R_CLUSTER_ROOTS):
        _add("silent_r_cluster", "Немая ร в кластере", "После จ, ศ, ส, ซ в ложном кластере буква ร не произносится (จริง → чинг, สร้าง → саанг)")

    # 6. True Cr cluster (กร, ขร, คร, ตร, ปร, พร)
    # Exclude positions already covered by ทร or รร
    stripped_for_cluster = text.replace("รร", "")
    for root in THR_AS_S_ROOTS:
        stripped_for_cluster = stripped_for_cluster.replace(root, "")
    if _TRUE_R_CLUSTER_RE.search(stripped_for_cluster):
        _add(
            "true_r_cluster",
            "Кластер с ร (в речи часто опускается)",
            "Истинный кластер Cr: тон задаёт 1-я согласная; в быстрой разговорной речи ร часто выпадает (ครับ → кхап)",
        )

    # 7. Final -ร pronounced /-n/ (แม่กน)
    stripped_for_final = _KARAN_R_RE.sub("", stripped_for_cluster)
    # Exclude บัตร / มิตร / บุตร where trailing ร after ต is silent in Thai
    if any(w in stripped_for_final for w in ("บัตร", "มิตร", "บุตร", "สมัคร", "เพชร", "จักร")):
        _add("silent_trailing_r", "Немая конечная ร после согласной", "В заимствованиях вроде บัตร / สมัคร конечная ร после смычной не читается")
    elif _FINAL_R_RE.search(stripped_for_final):
        _add("final_r_as_n", "Финаль -ร → -н (/n/)", "На конце слога буква ร всегда читается как звук «н» (แม่กน: อาหาร → аа-хаан)")

    return matches


def try_g2p_ipa(thai_text: str) -> Tuple[str, List[str]]:
    """Opportunistically obtain IPA and syllable tokens via PyThaiNLP/TLTK if installed.

    Returns `(ipa_str, syllables)` or `("", [])` when optional NLP packages are absent.
    """
    text = (thai_text or "").strip()
    if not text:
        return "", []

    syllables: List[str] = []
    ipa = ""
    try:
        from pythainlp.tokenize import subword_tokenize  # type: ignore

        syllables = [s.strip() for s in subword_tokenize(text, engine="tcc") if s.strip()]
    except Exception:
        syllables = []

    try:
        from pythainlp.transliterate import transliterate  # type: ignore

        ipa = (transliterate(text, engine="tltk_ipa") or "").strip()
    except Exception:
        try:
            import tltk  # type: ignore

            raw = tltk.nlp.th2ipa(text)
            ipa = (raw or "").replace("<s/>", " ").strip()
        except Exception:
            ipa = ""

    return ipa, syllables


def analyze_thai(thai_text: str) -> PhoneticAnalysis:
    """Run complete deterministic + optional G2P analysis on a Thai word or phrase."""
    text = (thai_text or "").strip()
    classes_used = sorted({
        get_consonant_class(ch)
        for ch in text
        if ch in ALL_CONSONANTS
    })
    marks_used = [TONE_MARKS[ch] for ch in text if ch in TONE_MARKS]
    r_rules = detect_r_rules(text)
    min_stage = compute_min_script_stage(text)
    ipa, syllables = try_g2p_ipa(text)
    return PhoneticAnalysis(
        thai=text,
        min_script_stage=min_stage,
        consonant_classes_used=classes_used,
        tone_marks_used=marks_used,
        r_rules=r_rules,
        g2p_ipa=ipa,
        syllables_hint=syllables,
    )


_FEMALE_MARKERS_RE = re.compile(r"(?:ค่ะ|คะ|จ้ะ|นะคะ|นะจ๊ะ|ดิฉัน)")
_MALE_MARKERS_RE = re.compile(r"(?:ครับ|คับ|นะครับ|ผม\b|กระผม)")


def select_tts_voice(
    thai_text: str,
    speaker_gender: Optional[str] = None,
    default_voice: str = DEFAULT_TH_MALE_VOICE,
) -> str:
    """Choose male (`NiwatNeural`) vs female (`PremwadeeNeural`) voice automatically.

    Defaults to male (`th-TH-NiwatNeural`) for a male learner's vocal shadowing,
    switching automatically to female (`th-TH-PremwadeeNeural`) when `speaker_gender=='female'`
    or when the Thai sentence contains female polite particles (`ค่ะ`, `คะ`).
    """
    if speaker_gender:
        g = speaker_gender.strip().lower()
        if g in ("f", "female", "woman", "wife"):
            return DEFAULT_TH_FEMALE_VOICE
        if g in ("m", "male", "man"):
            return DEFAULT_TH_MALE_VOICE

    text = thai_text or ""
    if _FEMALE_MARKERS_RE.search(text) and not _MALE_MARKERS_RE.search(text):
        return DEFAULT_TH_FEMALE_VOICE
    if _MALE_MARKERS_RE.search(text):
        return DEFAULT_TH_MALE_VOICE
    return default_voice
