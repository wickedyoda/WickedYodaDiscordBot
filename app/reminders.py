"""Personal reminders: SQLite store and due-scan helpers (no Discord imports)."""

from __future__ import annotations

import sqlite3
import threading
from datetime import UTC, datetime, timedelta

REPEAT_INTERVALS: dict[str, int] = {"daily": 86400, "weekly": 604800}
MIN_DURATION_SECONDS = 30
MAX_DURATION_SECONDS = 365 * 24 * 60 * 60
MAX_ACTIVE_PER_USER = 25


def utc_now() -> datetime:
    return datetime.now(UTC)


def iso_at(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def iso_now() -> str:
    return iso_at(utc_now())


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def repeat_interval_seconds(repeat: str | None) -> int | None:
    return REPEAT_INTERVALS.get(str(repeat or "none").strip().lower())


def next_occurrence(remind_at: str, repeat: str | None, *, now: datetime | None = None) -> str | None:
    """Next fire time for a repeating reminder, stepped past ``now``."""
    interval = repeat_interval_seconds(repeat)
    if interval is None:
        return None
    moment = parse_iso(remind_at)
    if moment is None:
        return None
    reference = now or utc_now()
    # Step in whole intervals so a daily 09:00 reminder stays at 09:00 even after downtime.
    step = timedelta(seconds=interval)
    if moment <= reference:
        elapsed = (reference - moment).total_seconds()
        moment += step * (int(elapsed // interval) + 1)
    return iso_at(moment)


class ReminderStore:
    def __init__(self, db_path: str) -> None:
        self._db_path = str(db_path)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, timeout=30, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._initialize()

    def _initialize(self) -> None:
        with self._lock, self._conn as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER,
                    channel_id INTEGER,
                    user_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    remind_at TEXT NOT NULL,
                    repeat TEXT NOT NULL DEFAULT 'none',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    delivered_at TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_reminders_due
                    ON reminders (status, remind_at);
                CREATE INDEX IF NOT EXISTS idx_reminders_user
                    ON reminders (user_id, guild_id, status);
                """
            )

    def create(
        self,
        *,
        user_id: int,
        text: str,
        remind_at: str,
        guild_id: int | None = None,
        channel_id: int | None = None,
        repeat: str = "none",
    ) -> int:
        guild_value: int | None = int(guild_id) if guild_id else None
        channel_value: int | None = int(channel_id) if channel_id else None
        with self._lock, self._conn as conn:
            cursor = conn.execute(
                """
                INSERT INTO reminders (guild_id, channel_id, user_id, text, remind_at, repeat, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    guild_value,
                    channel_value,
                    int(user_id),
                    str(text),
                    str(remind_at),
                    str(repeat or "none"),
                    iso_now(),
                ),
            )
            last_id = cursor.lastrowid
            if last_id is None:
                raise RuntimeError("SQLite did not return a reminder id")
            return int(last_id)

    def get(self, reminder_id: int) -> dict | None:
        with self._lock, self._conn as conn:
            row = conn.execute("SELECT * FROM reminders WHERE id = ?", (int(reminder_id),)).fetchone()
        return dict(row) if row else None

    def list_active(self, user_id: int, guild_id: int | None = None, limit: int = 50) -> list[dict]:
        clauses = ["user_id = ?", "status = 'active'"]
        params: list[object] = [int(user_id)]
        if guild_id is not None:
            clauses.append("guild_id = ?")
            params.append(int(guild_id))
        params.append(max(1, int(limit)))
        query = "SELECT * FROM reminders WHERE " + " AND ".join(clauses) + " ORDER BY remind_at ASC, id ASC LIMIT ?"
        with self._lock, self._conn as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def count_active(self, user_id: int) -> int:
        with self._lock, self._conn as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS total FROM reminders WHERE user_id = ? AND status = 'active'",
                (int(user_id),),
            ).fetchone()
        return int(row["total"] if row else 0)

    def cancel(self, reminder_id: int, user_id: int) -> bool:
        with self._lock, self._conn as conn:
            cursor = conn.execute(
                "UPDATE reminders SET status = 'cancelled' WHERE id = ? AND user_id = ? AND status = 'active'",
                (int(reminder_id), int(user_id)),
            )
            return cursor.rowcount > 0

    def due(self, *, now: str | None = None, limit: int = 50) -> list[dict]:
        moment = now or iso_now()
        with self._lock, self._conn as conn:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE status = 'active' AND remind_at <= ? ORDER BY remind_at ASC, id ASC LIMIT ?",
                (str(moment), max(1, int(limit))),
            ).fetchall()
        return [dict(row) for row in rows]

    def mark_fired(self, reminder_id: int, *, delivered: bool = True, now: datetime | None = None) -> None:
        """Close a one-shot reminder, or reschedule a repeating one to its next occurrence."""
        with self._lock, self._conn as conn:
            row = conn.execute("SELECT * FROM reminders WHERE id = ?", (int(reminder_id),)).fetchone()
            if row is None:
                return
            reference = now or utc_now()
            delivered_at = iso_at(reference) if delivered else None
            repeat = str(row["repeat"] or "none")
            if repeat_interval_seconds(repeat) is not None:
                upcoming = next_occurrence(str(row["remind_at"]), repeat, now=reference)
                conn.execute(
                    "UPDATE reminders SET remind_at = ?, delivered_at = ? WHERE id = ?",
                    (upcoming, delivered_at, int(reminder_id)),
                )
            else:
                conn.execute(
                    "UPDATE reminders SET status = 'done', delivered_at = ? WHERE id = ?",
                    (delivered_at, int(reminder_id)),
                )
