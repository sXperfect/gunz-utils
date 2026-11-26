"""Persistent SQLite WAL-mode key-value JSON cache for Gunz tools."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
from __future__ import annotations

import contextlib
import json
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

__author__ = "Yeremia Gunawan Adhisantoso"
__email__ = "yeremiag@gmail.com"
__license__ = "Clear BSD"


class SQLiteKVCache:
    """Persistent WAL-mode SQLite JSON key-value store with metadata invalidation.

    Suitable for CLI tools, linters, and build caches that need fast incremental
    lookups without rewriting an entire JSON file on every run.
    """

    def __init__(self,
        db_path: str | Path,
        *,
        metadata: dict[str, str] | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self._metadata = dict(metadata) if metadata else {}
        self._conn: sqlite3.Connection | None = None
        self._pending: dict[str, dict[str, Any]] = {}
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _init_db(self) -> None:
        if self.db_path.is_symlink():
            return
        try:
            conn = self._connect()
            conn.execute(
                "CREATE TABLE IF NOT EXISTS meta ("
                "key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS entries ("
                "key TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            if self._metadata:
                existing = dict(
                    conn.execute("SELECT key, value FROM meta").fetchall()
                )
                if existing != self._metadata:
                    conn.execute("DELETE FROM entries")
                    conn.execute("DELETE FROM meta")
                    conn.executemany(
                        "INSERT INTO meta (key, value) VALUES (?, ?)",
                        list(self._metadata.items()),
                    )
            conn.commit()
            self._conn = conn
        except (sqlite3.Error, OSError):
            with contextlib.suppress(OSError):
                self.db_path.unlink(missing_ok=True)
            self._conn = None

    def get(self,
        key: str,
    ) -> dict[str, Any] | None:
        """Return the cached JSON dict for ``key``, or None on miss/corruption."""
        if key in self._pending:
            return self._pending[key]
        if self._conn is None:
            return None
        try:
            row = self._conn.execute(
                "SELECT payload FROM entries WHERE key = ?",
                (key,),
            ).fetchone()
            if row is None:
                return None
            decoded = json.loads(row[0])
            return decoded if isinstance(decoded, dict) else None
        except (sqlite3.Error, ValueError, TypeError):
            return None

    def put(self,
        key: str,
        record: dict[str, Any],
    ) -> None:
        """Stage a single JSON dict record for persistence on :meth:`flush`."""
        self._pending[key] = record

    def put_many(self,
        items: Iterable[tuple[str, dict[str, Any]]],
    ) -> None:
        """Stage multiple ``(key, record)`` pairs for a single batched commit."""
        for key, record in items:
            self._pending[key] = record

    def delete(self,
        key: str,
    ) -> None:
        """Delete ``key`` from both pending writes and the database."""
        self._pending.pop(key, None)
        if self._conn is None:
            return
        with contextlib.suppress(sqlite3.Error):
            self._conn.execute("DELETE FROM entries WHERE key = ?", (key,))
            self._conn.commit()

    def clear(self) -> None:
        """Remove all cached entries while keeping metadata intact."""
        self._pending.clear()
        if self._conn is None:
            return
        with contextlib.suppress(sqlite3.Error):
            self._conn.execute("DELETE FROM entries")
            self._conn.commit()

    def flush(self) -> None:
        """Commit all staged entries in a single SQLite transaction."""
        if not self._pending or self._conn is None:
            return
        try:
            rows = [
                (key, json.dumps(record, sort_keys=True))
                for key, record in self._pending.items()
            ]
            with self._conn:
                self._conn.executemany(
                    "INSERT OR REPLACE INTO entries (key, payload) VALUES (?, ?)",
                    rows,
                )
            self._pending.clear()
        except (sqlite3.Error, OSError):
            pass

    def close(self) -> None:
        """Flush staged entries and close the underlying SQLite connection."""
        self.flush()
        if self._conn is not None:
            with contextlib.suppress(sqlite3.Error):
                self._conn.close()
            self._conn = None

    def __enter__(self) -> SQLiteKVCache:
        return self

    def __exit__(self,
        exc_type: object,
        exc_val: object,
        exc_tb: object,
    ) -> None:
        self.close()


__all__ = ["SQLiteKVCache"]
