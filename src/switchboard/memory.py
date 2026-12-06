"""Privacy-preserving SQLite cross-call memory store.

Raw caller phone numbers are NEVER stored on disk — only salted HMAC-SHA256 digests
are persisted as lookup keys so returning callers keep their evidence dossiers and
NPC emotional states across phone calls.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import time
from typing import Any


class DossierStore:
    """Thread-safe lightweight SQLite store for persistent caller case state."""

    def __init__(self, db_path: str = ":memory:", salt: str | None = None) -> None:
        self.db_path = db_path
        self._salt = (salt or os.environ.get("CALLER_HASH_SALT") or "switchboard-1947-local-salt").encode("utf-8")
        if db_path != ":memory:":
            parent = os.path.dirname(os.path.abspath(db_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS caller_dossiers (
                caller_hash TEXT NOT NULL,
                case_id TEXT NOT NULL,
                call_count INTEGER NOT NULL DEFAULT 1,
                state_json TEXT NOT NULL,
                updated_at REAL NOT NULL,
                PRIMARY KEY (caller_hash, case_id)
            )
            """
        )
        self._conn.commit()

    def hash_caller(self, caller_id: str) -> str:
        """Return a 32-hex-char salted HMAC-SHA256 pseudonym for a caller phone number."""
        normalized = caller_id.strip().lower() or "anonymous"
        return hmac.new(self._salt, normalized.encode("utf-8"), hashlib.sha256).hexdigest()[:32]

    def load(self, caller_id: str, case_id: str) -> tuple[int, dict[str, Any]] | None:
        """Load persisted `(call_count, state_dict)` for `(caller_id, case_id)` if present."""
        chash = self.hash_caller(caller_id)
        row = self._conn.execute(
            "SELECT call_count, state_json FROM caller_dossiers WHERE caller_hash = ? AND case_id = ?",
            (chash, case_id),
        ).fetchone()
        if not row:
            return None
        return int(row[0]), json.loads(row[1])

    def save(self, caller_id: str, case_id: str, call_count: int, state: dict[str, Any]) -> str:
        """Upsert serialized dossier state and return the hashed caller pseudonym."""
        chash = self.hash_caller(caller_id)
        self._conn.execute(
            """
            INSERT INTO caller_dossiers (caller_hash, case_id, call_count, state_json, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(caller_hash, case_id) DO UPDATE SET
              call_count = excluded.call_count,
              state_json = excluded.state_json,
              updated_at = excluded.updated_at
            """,
            (chash, case_id, int(call_count), json.dumps(state, separators=(",", ":")), time.time()),
        )
        self._conn.commit()
        return chash

    def reset(self, caller_id: str, case_id: str) -> None:
        chash = self.hash_caller(caller_id)
        self._conn.execute(
            "DELETE FROM caller_dossiers WHERE caller_hash = ? AND case_id = ?",
            (chash, case_id),
        )
        self._conn.commit()

    def count_rows(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM caller_dossiers").fetchone()
        return int(row[0]) if row else 0

    def close(self) -> None:
        self._conn.close()
