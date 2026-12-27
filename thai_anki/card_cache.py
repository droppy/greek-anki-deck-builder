"""SQLite card cache for `thai_anki` with `prompt_sha` + `model` fingerprinting.

Persists generated vocabulary, phrase, and script-mnemonic JSON blobs so runs
are 100% resumable via `--refresh` and zero-cost repackageable from cache.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_SCHEMA = """\
CREATE TABLE IF NOT EXISTS card_cache (
    item_key     TEXT PRIMARY KEY,
    item_kind    TEXT NOT NULL,
    thai_text    TEXT NOT NULL,
    card_json    TEXT NOT NULL,
    model        TEXT NOT NULL,
    prompt_sha   TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cache_kind ON card_cache(item_kind);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ThaiCardCache:
    """Thread-confined SQLite WAL cache for generated Thai Anki cards."""

    def __init__(self, db_path: str | Path = "thai_card_cache.sq3"):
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

    def __enter__(self) -> "ThaiCardCache":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def store(
        self,
        item_key: str,
        item_kind: str,
        thai_text: str,
        card_data: dict,
        model: str,
        prompt_sha: Optional[str] = None,
    ) -> None:
        """Upsert a validated card dict into `card_cache`."""
        conn = self._get_conn()
        now = _now_iso()
        payload = json.dumps(card_data, ensure_ascii=False)
        conn.execute(
            "INSERT INTO card_cache (item_key, item_kind, thai_text, card_json, model, "
            "prompt_sha, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(item_key) DO UPDATE SET "
            "item_kind=excluded.item_kind, thai_text=excluded.thai_text, "
            "card_json=excluded.card_json, model=excluded.model, "
            "prompt_sha=excluded.prompt_sha, updated_at=excluded.updated_at",
            (item_key, item_kind, thai_text, payload, model, prompt_sha, now, now),
        )
        conn.commit()

    def get(self, item_key: str) -> Optional[dict]:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT card_json FROM card_cache WHERE item_key=?", (item_key,)
        ).fetchone()
        return json.loads(row["card_json"]) if row else None

    def get_batch(self, keys: List[str]) -> Dict[str, dict]:
        conn = self._get_conn()
        result: Dict[str, dict] = {}
        for i in range(0, len(keys), 500):
            chunk = keys[i : i + 500]
            placeholders = ",".join("?" * len(chunk))
            for row in conn.execute(
                f"SELECT item_key, card_json FROM card_cache WHERE item_key IN ({placeholders})",
                chunk,
            ):
                result[row["item_key"]] = json.loads(row["card_json"])
        return result

    def fingerprints(self, keys: List[str]) -> Dict[str, Tuple[str, Optional[str]]]:
        """Return `{item_key: (model, prompt_sha)}` for cached items among `keys`."""
        conn = self._get_conn()
        result: Dict[str, Tuple[str, Optional[str]]] = {}
        for i in range(0, len(keys), 500):
            chunk = keys[i : i + 500]
            placeholders = ",".join("?" * len(chunk))
            for row in conn.execute(
                f"SELECT item_key, model, prompt_sha FROM card_cache "
                f"WHERE item_key IN ({placeholders})",
                chunk,
            ):
                result[row["item_key"]] = (row["model"], row["prompt_sha"])
        return result

    def freshness(
        self,
        keys: List[str],
        expected_model: str,
        expected_sha: str,
    ) -> Tuple[List[str], List[str]]:
        """Classify `keys` into `(missing_keys, outdated_keys)`."""
        fps = self.fingerprints(keys)
        missing: List[str] = []
        outdated: List[str] = []
        for k in keys:
            if k not in fps:
                missing.append(k)
            elif fps[k] != (expected_model, expected_sha):
                outdated.append(k)
        return missing, outdated

    def stats(self) -> dict:
        conn = self._get_conn()
        total = int(conn.execute("SELECT COUNT(*) FROM card_cache").fetchone()[0])
        by_kind = {
            r["item_kind"]: int(r["cnt"])
            for r in conn.execute(
                "SELECT item_kind, COUNT(*) AS cnt FROM card_cache GROUP BY item_kind"
            )
        }
        by_model = {
            r["model"]: int(r["cnt"])
            for r in conn.execute(
                "SELECT model, COUNT(*) AS cnt FROM card_cache GROUP BY model"
            )
        }
        return {"total": total, "by_kind": by_kind, "models": by_model}
