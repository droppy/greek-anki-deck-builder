"""Unified SQLite Frequency & Curriculum Database (`thai_words.sq3`).

Combines:
1. Built-in curated Thailand-relocation A1 & A2 vocabulary (`lexicon_data.py`)
   and 80/20 male-biased conversational phrases (`phrases.py`) — works 100% offline.
2. Optional corpus frequency expansion (`import_corpus`) via `wordfreq` (Zipf
   subtitles/web scores) + `pythainlp.corpus.thai_words()` / `ttc` / `tnc` to scale
   the database up to 4,000+ frequency-ranked lemmas for A2+/B1+ range builds.
3. Optional external CSV import (`import_csv`) and interactive `add` / `skip`
   commands mirroring `greek_anki` and `english_anki`.
"""
from __future__ import annotations

import csv
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .lexicon_data import get_builtin_lexicon
from .phonetics import compute_min_script_stage
from .phrases import THAILAND_PHRASES

PENDING = 0
CACHED = 1
SKIPPED = 2

_THAI_ONLY_RE = re.compile(r"^[\u0e01-\u0e4e\u0e2f\u0e46]+$")

_SCHEMA = """\
CREATE TABLE IF NOT EXISTS words (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    key              TEXT NOT NULL UNIQUE,
    thai             TEXT NOT NULL,
    entry_kind       TEXT NOT NULL DEFAULT 'vocab', -- 'vocab' or 'phrase'
    russian_seed     TEXT NOT NULL DEFAULT '',
    pos              TEXT NOT NULL DEFAULT '',
    category         TEXT NOT NULL DEFAULT 'general',
    level            TEXT NOT NULL DEFAULT 'A1',    -- 'A1', 'A2', 'B1'
    stage            INTEGER NOT NULL DEFAULT 6,    -- 1..7 curriculum stage
    min_script_stage INTEGER NOT NULL DEFAULT 1,    -- 1..5 deterministic unlock stage
    freq_rank        INTEGER NOT NULL DEFAULT 99999,
    zipf_score       REAL NOT NULL DEFAULT 0.0,
    speaker          TEXT NOT NULL DEFAULT 'male',  -- 'male' or 'female'
    recall_flag      INTEGER NOT NULL DEFAULT 1,    -- 1 = active RU->TH card, 0 = passive
    notes_seed       TEXT NOT NULL DEFAULT '',
    tts_override     TEXT NOT NULL DEFAULT '',
    source           TEXT NOT NULL DEFAULT 'builtin',
    status           INTEGER NOT NULL DEFAULT 0,    -- 0=pending, 1=cached, 2=skipped
    created_at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_words_stage ON words(stage);
CREATE INDEX IF NOT EXISTS idx_words_level ON words(level);
CREATE INDEX IF NOT EXISTS idx_words_rank ON words(freq_rank);
CREATE INDEX IF NOT EXISTS idx_words_status ON words(status);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_thai_key(thai: str, entry_kind: str = "vocab") -> str:
    """Build a canonical key for a Thai word or phrase."""
    clean = re.sub(r"\s+", " ", (thai or "").strip())
    prefix = "phrase" if entry_kind == "phrase" else "vocab"
    return f"{prefix}:{clean}"


@dataclass
class WordRecord:
    """Row representation from `thai_words.sq3`."""

    key: str
    thai: str
    entry_kind: str
    russian_seed: str
    pos: str
    category: str
    level: str
    stage: int
    min_script_stage: int
    freq_rank: int
    zipf_score: float
    speaker: str
    recall_flag: int
    notes_seed: str
    tts_override: str
    source: str
    status: int


class ThaiWordDB:
    """SQLite manager for Thai frequency words and relocation phrases."""

    def __init__(self, db_path: str | Path = "thai_words.sq3"):
        self.db_path = Path(db_path)
        self._conn: Optional[sqlite3.Connection] = None

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(_SCHEMA)
            self._conn.commit()
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "ThaiWordDB":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def count(self) -> int:
        conn = self._get_conn()
        return int(conn.execute("SELECT COUNT(*) FROM words").fetchone()[0])

    def ensure_seeded(self) -> dict:
        """Seed built-in A1/A2 lexicon and Thailand relocation phrases if empty or missing."""
        return self.seed_builtin()

    def seed_builtin(self) -> dict:
        """Idempotently upsert built-in A1/A2 vocabulary & relocation phrases."""
        conn = self._get_conn()
        now = _now_iso()
        added_vocab = 0
        added_phrases = 0

        for entry in get_builtin_lexicon():
            min_stage = compute_min_script_stage(entry.thai)
            # Strict script-unlock invariant: Stages 1..5 never show an untaught glyph!
            eff_stage = max(entry.stage, min_stage) if entry.stage <= 5 else entry.stage
            recall = 1 if entry.level == "A1" else 0
            key = normalize_thai_key(entry.thai, "vocab")

            cur = conn.execute(
                "INSERT INTO words (key, thai, entry_kind, russian_seed, pos, category, "
                "level, stage, min_script_stage, freq_rank, zipf_score, speaker, "
                "recall_flag, notes_seed, tts_override, source, status, created_at) "
                "VALUES (?, ?, 'vocab', ?, ?, ?, ?, ?, ?, ?, ?, 'male', ?, ?, '', 'builtin', 0, ?) "
                "ON CONFLICT(key) DO UPDATE SET "
                "russian_seed=excluded.russian_seed, pos=excluded.pos, category=excluded.category, "
                "level=excluded.level, stage=excluded.stage, min_script_stage=excluded.min_script_stage, "
                "freq_rank=excluded.freq_rank, recall_flag=excluded.recall_flag, notes_seed=excluded.notes_seed",
                (
                    key, entry.thai, entry.russian, entry.pos, entry.category,
                    entry.level, eff_stage, min_stage, entry.rank,
                    round(max(3.5, 7.0 - entry.rank * 0.006), 2),
                    recall, entry.note, now,
                ),
            )
            if cur.rowcount:
                added_vocab += 1

        for idx, p in enumerate(THAILAND_PHRASES, start=1):
            min_stage = compute_min_script_stage(p.thai)
            eff_stage = max(p.stage, min_stage) if p.stage <= 5 else p.stage
            # Phrases are high-utility conversational chunks -> RecallFlag=1 on A1, configurable on A2
            recall = 1 if p.level == "A1" else 0
            key = normalize_thai_key(p.thai, "phrase")
            cur = conn.execute(
                "INSERT INTO words (key, thai, entry_kind, russian_seed, pos, category, "
                "level, stage, min_script_stage, freq_rank, zipf_score, speaker, "
                "recall_flag, notes_seed, tts_override, source, status, created_at) "
                "VALUES (?, ?, 'phrase', ?, 'phrase', ?, ?, ?, ?, ?, 5.5, ?, ?, ?, ?, 'builtin', 0, ?) "
                "ON CONFLICT(key) DO UPDATE SET "
                "russian_seed=excluded.russian_seed, category=excluded.category, "
                "level=excluded.level, stage=excluded.stage, min_script_stage=excluded.min_script_stage, "
                "speaker=excluded.speaker, recall_flag=excluded.recall_flag, "
                "notes_seed=excluded.notes_seed, tts_override=excluded.tts_override",
                (
                    key, p.thai, p.russian, p.category, p.level, eff_stage,
                    min_stage, idx, p.speaker, recall, p.notes_ru, p.tts_override, now,
                ),
            )
            if cur.rowcount:
                added_phrases += 1

        conn.commit()
        return {"vocab_upserted": added_vocab, "phrases_upserted": added_phrases}

    def import_corpus(self, max_words: int = 2500) -> dict:
        """Expand `thai_words.sq3` using `wordfreq` + `pythainlp` dictionary validation.

        Keeps built-in curated A1/A2 entries intact and appends clean ranked Thai lemmas
        into Stage 6 (top A1 ranks), Stage 7 (A2 ranks up to ~1,600), and Stage 8/B1 reserve.
        """
        try:
            from wordfreq import top_n_list, zipf_frequency  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Optional corpus packages not installed. Run:\n  pip install -e \".[thai]\""
            ) from exc

        valid_lexicon = None
        ttc_boost: Dict[str, int] = {}
        try:
            from pythainlp.corpus import thai_words  # type: ignore

            valid_lexicon = set(thai_words())
        except Exception:
            valid_lexicon = None

        try:
            from pythainlp.corpus import ttc  # type: ignore

            for w, cnt in ttc.word_freqs():
                if w and cnt > 0:
                    ttc_boost[w] = int(cnt)
        except Exception:
            pass

        conn = self._get_conn()
        existing_thai = {
            r[0] for r in conn.execute("SELECT thai FROM words WHERE entry_kind='vocab'")
        }
        max_rank_row = conn.execute(
            "SELECT COALESCE(MAX(freq_rank), 0) FROM words WHERE entry_kind='vocab'"
        ).fetchone()
        next_rank = int(max_rank_row[0]) + 1

        candidates = top_n_list("th", max_words * 4)
        added = 0
        skipped_invalid = 0
        now = _now_iso()

        for token in candidates:
            if next_rank > max_words:
                break
            w = token.strip()
            if len(w) < 2 or w in existing_thai or not _THAI_ONLY_RE.match(w):
                continue
            if valid_lexicon is not None and w not in valid_lexicon:
                skipped_invalid += 1
                continue

            z = float(zipf_frequency(w, "th"))
            if w in ttc_boost and ttc_boost[w] >= 20:
                z = round(z + 0.15, 2)

            min_stage = compute_min_script_stage(w)
            if next_rank <= 600:
                level, stage, recall = "A1", 6, 1
            elif next_rank <= 1600:
                level, stage, recall = "A2", 7, 0
            else:
                level, stage, recall = "B1", 7, 0

            key = normalize_thai_key(w, "vocab")
            conn.execute(
                "INSERT OR IGNORE INTO words (key, thai, entry_kind, russian_seed, pos, "
                "category, level, stage, min_script_stage, freq_rank, zipf_score, speaker, "
                "recall_flag, notes_seed, tts_override, source, status, created_at) "
                "VALUES (?, ?, 'vocab', '', '', 'corpus_freq', ?, ?, ?, ?, ?, 'male', ?, '', '', 'wordfreq', 0, ?)",
                (key, w, level, stage, min_stage, next_rank, z, recall, now),
            )
            existing_thai.add(w)
            next_rank += 1
            added += 1

        conn.commit()
        return {"added": added, "skipped_fragments": skipped_invalid, "total_rank": next_rank - 1}

    def import_csv(self, csv_path: str | Path) -> dict:
        """Import a custom frequency CSV (`thai,frequency[,russian,level]`)."""
        path = Path(csv_path)
        conn = self._get_conn()
        existing_thai = {
            r[0] for r in conn.execute("SELECT thai FROM words WHERE entry_kind='vocab'")
        }
        max_rank = int(
            conn.execute("SELECT COALESCE(MAX(freq_rank), 0) FROM words WHERE entry_kind='vocab'").fetchone()[0]
        )
        added = 0
        dupes = 0
        now = _now_iso()

        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header and header[0].strip() and _THAI_ONLY_RE.match(header[0].strip()):
                # First row was data, not a header
                rows_iter = [header] + list(reader)
            else:
                rows_iter = list(reader)

            for row in rows_iter:
                if not row or not row[0].strip():
                    continue
                w = row[0].strip()
                if w in existing_thai:
                    dupes += 1
                    continue
                ru_seed = row[2].strip() if len(row) > 2 else ""
                max_rank += 1
                lv = (row[3].strip().upper() if len(row) > 3 and row[3].strip() else
                      ("A1" if max_rank <= 600 else ("A2" if max_rank <= 1600 else "B1")))
                stage = 6 if lv == "A1" else 7
                recall = 1 if lv == "A1" else 0
                min_stage = compute_min_script_stage(w)
                key = normalize_thai_key(w, "vocab")
                conn.execute(
                    "INSERT OR IGNORE INTO words (key, thai, entry_kind, russian_seed, pos, "
                    "category, level, stage, min_script_stage, freq_rank, zipf_score, speaker, "
                    "recall_flag, notes_seed, tts_override, source, status, created_at) "
                    "VALUES (?, ?, 'vocab', ?, '', 'csv_import', ?, ?, ?, ?, 0.0, 'male', ?, '', '', 'csv', 0, ?)",
                    (key, w, ru_seed, lv, stage, min_stage, max_rank, recall, now),
                )
                existing_thai.add(w)
                added += 1

        conn.commit()
        return {"added": added, "duplicates_skipped": dupes}

    def add_user_entry(
        self,
        thai: str,
        entry_kind: str = "vocab",
        level: str = "A1",
        stage: Optional[int] = None,
        speaker: str = "male",
    ) -> WordRecord:
        """Add or fetch a user-supplied Thai word or phrase."""
        conn = self._get_conn()
        clean = thai.strip()
        if not entry_kind or entry_kind == "auto":
            entry_kind = "phrase" if (" " in clean or len(clean) >= 12) else "vocab"
        key = normalize_thai_key(clean, entry_kind)
        existing = self.get_by_key(key)
        if existing:
            return existing

        min_stage = compute_min_script_stage(clean)
        eff_stage = stage if stage is not None else (6 if level.upper() == "A1" else 7)
        recall = 1 if level.upper() == "A1" else 0
        max_rank = int(
            conn.execute("SELECT COALESCE(MAX(freq_rank), 0) FROM words").fetchone()[0]
        ) + 1

        conn.execute(
            "INSERT INTO words (key, thai, entry_kind, russian_seed, pos, category, "
            "level, stage, min_script_stage, freq_rank, zipf_score, speaker, "
            "recall_flag, notes_seed, tts_override, source, status, created_at) "
            "VALUES (?, ?, ?, '', '', 'user_added', ?, ?, ?, ?, 5.0, ?, ?, '', '', 'user', 0, ?)",
            (key, clean, entry_kind, level.upper(), eff_stage, min_stage, max_rank, speaker, recall, _now_iso()),
        )
        conn.commit()
        rec = self.get_by_key(key)
        assert rec is not None
        return rec

    def skip_entries(self, thai_items: List[str], reason: str = "") -> int:
        conn = self._get_conn()
        count = 0
        for item in thai_items:
            clean = item.strip()
            cur = conn.execute(
                "UPDATE words SET status=?, notes_seed=CASE WHEN ?!='' THEN ? ELSE notes_seed END "
                "WHERE thai=?",
                (SKIPPED, reason, reason, clean),
            )
            count += cur.rowcount
        conn.commit()
        return count

    def get_by_key(self, key: str) -> Optional[WordRecord]:
        conn = self._get_conn()
        row = conn.execute("SELECT * FROM words WHERE key=?", (key,)).fetchone()
        return self._row_to_record(row) if row else None

    def query_entries(
        self,
        stages: Optional[List[int]] = None,
        level: Optional[str] = None,
        rank_range: Optional[tuple] = None,
        category: Optional[str] = None,
        entry_kind: Optional[str] = None,
        include_skipped: bool = False,
    ) -> List[WordRecord]:
        """Query ordered lexicon & phrase entries matching the given filters."""
        conn = self._get_conn()
        clauses = []
        params: list = []

        if not include_skipped:
            clauses.append("status != ?")
            params.append(SKIPPED)
        if stages is not None:
            placeholders = ",".join("?" * len(stages))
            clauses.append(f"stage IN ({placeholders})")
            params.extend(stages)
        if level and level.lower() != "all":
            lv = level.upper()
            if lv == "A1":
                clauses.append("level = 'A1'")
            elif lv == "A2":
                clauses.append("level IN ('A1', 'A2')")
            elif lv == "A2_ONLY":
                clauses.append("level = 'A2'")
            else:
                clauses.append("level = ?")
                params.append(lv)
        if rank_range is not None:
            start_r, end_r = rank_range
            clauses.append("entry_kind = 'vocab' AND freq_rank BETWEEN ? AND ?")
            params.extend([start_r, end_r])
        if category:
            clauses.append("category = ?")
            params.append(category)
        if entry_kind:
            clauses.append("entry_kind = ?")
            params.append(entry_kind)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        # Order by stage first, then interleave phrases & high-ranked words smoothly
        rows = conn.execute(
            f"SELECT * FROM words {where_sql} "
            f"ORDER BY stage ASC, freq_rank ASC, id ASC",
            params,
        ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def summary_by_stage(self) -> List[dict]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT stage, level, entry_kind, COUNT(*) AS cnt "
            "FROM words WHERE status != ? "
            "GROUP BY stage, level, entry_kind ORDER BY stage, entry_kind",
            (SKIPPED,),
        ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> WordRecord:
        return WordRecord(
            key=row["key"],
            thai=row["thai"],
            entry_kind=row["entry_kind"],
            russian_seed=row["russian_seed"],
            pos=row["pos"],
            category=row["category"],
            level=row["level"],
            stage=int(row["stage"]),
            min_script_stage=int(row["min_script_stage"]),
            freq_rank=int(row["freq_rank"]),
            zipf_score=float(row["zipf_score"]),
            speaker=row["speaker"],
            recall_flag=int(row["recall_flag"]),
            notes_seed=row["notes_seed"],
            tts_override=row["tts_override"],
            source=row["source"],
            status=int(row["status"]),
        )
