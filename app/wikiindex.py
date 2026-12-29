"""SQLite plumbing shared by the wiki-backed game indexes.

Once Human and the seven `app/wikigame.py` catalogs both keep an ``entities``
table plus a ``meta`` key/value table, so the connection, metadata and
autocomplete helpers are identical. They live here once; each database still
owns its own schema, ingest and formatters.

Subclasses must set ``db_path``, ``_lock`` and ``_conn`` in their own
``__init__`` and provide ``_hydrate(row)``.
"""

from __future__ import annotations

import difflib
import sqlite3
import threading
from typing import Any

from app.wikitext import normalize_name

_ORDER = "ORDER BY length(name_norm), CASE WHEN summary <> '' THEN 0 ELSE 1 END, title"


class WikiIndexStore:
    """Connection, meta, suggestion and random-lookup helpers for a wiki index."""

    db_path: str
    _lock: threading.RLock
    _conn: sqlite3.Connection | None

    # ------------------------------------------------------------------ plumbing

    def _connect(self) -> sqlite3.Connection:
        with self._lock:
            if self._conn is None:
                self._conn = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False)
                self._conn.row_factory = sqlite3.Row
            return self._conn

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    def ready(self) -> bool:
        try:
            conn = self._connect()
            with self._lock:
                row = conn.execute("SELECT COUNT(*) AS n FROM entities").fetchone()
        except sqlite3.Error:
            return False
        return bool(row and row["n"])

    def metadata(self) -> dict[str, str]:
        try:
            conn = self._connect()
            with self._lock:
                rows = conn.execute("SELECT key, value FROM meta").fetchall()
        except sqlite3.Error:
            return {}
        return {row["key"]: row["value"] for row in rows}

    def set_meta(self, key: str, value: str) -> None:
        conn = self._connect()
        with self._lock, conn:
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (str(key), str(value)))

    # ------------------------------------------------------------------ queries

    def suggestions(self, query: str, kinds: tuple[str, ...] | None = None, limit: int = 25) -> list[str]:
        conn = self._connect()
        norm = normalize_name(query)
        scope = ""
        params: list[Any] = []
        if kinds:
            scope = " AND kind IN (" + ",".join("?" for _ in kinds) + ")"
            params = list(kinds)
        with self._lock:
            if not norm:
                rows = conn.execute(
                    f"SELECT name FROM entities WHERE 1=1{scope} GROUP BY name ORDER BY name LIMIT ?", params + [limit]
                ).fetchall()
                return [row["name"] for row in rows]
            names: list[str] = []
            for clause in (f"{norm}%", f"%{norm}%"):
                remaining = limit - len(names)
                if remaining <= 0:
                    break
                rows = conn.execute(
                    f"""
                    SELECT name, MIN(length(name_norm)) AS closeness FROM entities
                    WHERE name_norm LIKE ?{scope} GROUP BY name ORDER BY closeness, name LIMIT ?
                    """,
                    [clause, *params, remaining],
                ).fetchall()
                names.extend(row["name"] for row in rows if row["name"] not in names)
            if not names:
                lookup = {
                    row["name_norm"]: row["name"]
                    for row in conn.execute(
                        f"SELECT name_norm, MAX(name) AS name FROM entities WHERE 1=1{scope} GROUP BY name_norm", params
                    ).fetchall()
                }
                for match in difflib.get_close_matches(norm, list(lookup), n=limit, cutoff=0.6):
                    names.append(lookup[match])
        return names[:limit]

    def random_entity(self, kind: str | None = None) -> dict | None:
        conn = self._connect()
        with self._lock:
            if kind:
                row = conn.execute("SELECT * FROM entities WHERE kind = ? ORDER BY RANDOM() LIMIT 1", (kind,)).fetchone()
            else:
                row = conn.execute("SELECT * FROM entities ORDER BY RANDOM() LIMIT 1").fetchone()
        return self._hydrate(row) if row else None

    def _hydrate(self, row: sqlite3.Row) -> dict:  # pragma: no cover - implemented by each index
        raise NotImplementedError
