"""Reminder store, schedule maths and command registration."""

from __future__ import annotations

from datetime import UTC, datetime

from app.reminders import (
    MAX_ACTIVE_PER_USER,
    ReminderStore,
    iso_at,
    next_occurrence,
    parse_iso,
    repeat_interval_seconds,
)


def _dt(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)


def test_iso_roundtrip() -> None:
    moment = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert iso_at(moment) == "2026-01-02 03:04:05"
    assert parse_iso("2026-01-02 03:04:05") == moment
    assert parse_iso("not a date") is None
    assert parse_iso(None) is None


def test_repeat_intervals() -> None:
    assert repeat_interval_seconds("daily") == 86400
    assert repeat_interval_seconds("weekly") == 604800
    assert repeat_interval_seconds("none") is None
    assert repeat_interval_seconds(None) is None
    assert repeat_interval_seconds("Daily") == 86400


def test_next_occurrence_none_for_one_shot() -> None:
    assert next_occurrence("2026-01-01 09:00:00", "none") is None


def test_next_occurrence_daily_steps_past_now() -> None:
    now = _dt("2026-01-03 10:00:00")
    # Missed two days of a 09:00 daily reminder: next is the coming 09:00.
    assert next_occurrence("2026-01-01 09:00:00", "daily", now=now) == "2026-01-04 09:00:00"
    # Exactly at the scheduled moment counts as needing the next day.
    assert next_occurrence("2026-01-03 10:00:00", "daily", now=now) == "2026-01-04 10:00:00"


def test_next_occurrence_weekly_keeps_weekday_and_time() -> None:
    now = _dt("2026-01-10 12:00:00")
    assert next_occurrence("2026-01-05 08:30:00", "weekly", now=now) == "2026-01-12 08:30:00"


def test_store_create_list_cancel(tmp_path) -> None:
    store = ReminderStore(str(tmp_path / "r.db"))
    first = store.create(user_id=1, guild_id=10, text="one", remind_at="2026-01-01 00:00:00")
    store.create(user_id=1, guild_id=10, text="two", remind_at="2026-01-02 00:00:00", channel_id=555)
    store.create(user_id=2, guild_id=10, text="other user", remind_at="2026-01-03 00:00:00")
    store.create(user_id=1, guild_id=20, text="other guild", remind_at="2026-01-04 00:00:00")

    mine = store.list_active(1, guild_id=10)
    assert [row["text"] for row in mine] == ["one", "two"]
    assert mine[1]["channel_id"] == 555
    assert store.count_active(1) == 3

    assert store.cancel(first, user_id=2) is False  # not the owner
    assert store.cancel(first, user_id=1) is True
    assert store.cancel(first, user_id=1) is False  # already cancelled
    assert [row["text"] for row in store.list_active(1, guild_id=10)] == ["two"]
    assert store.count_active(1) == 2


def test_store_due_and_mark_fired_one_shot(tmp_path) -> None:
    store = ReminderStore(str(tmp_path / "r.db"))
    rid = store.create(user_id=1, guild_id=10, text="ping", remind_at="2026-01-01 00:00:00")

    assert store.due(now="2025-12-31 23:59:59") == []
    due = store.due(now="2026-01-01 00:00:00")
    assert len(due) == 1 and due[0]["id"] == rid

    store.mark_fired(rid, delivered=True, now=_dt("2026-01-01 00:00:10"))
    assert store.due(now="2026-01-02 00:00:00") == []
    row = store.get(rid)
    assert row["status"] == "done"
    assert row["delivered_at"] == "2026-01-01 00:00:10"
    assert store.list_active(1, guild_id=10) == []


def test_store_mark_fired_repeat_reschedules(tmp_path) -> None:
    store = ReminderStore(str(tmp_path / "r.db"))
    rid = store.create(user_id=1, guild_id=10, text="daily standup", remind_at="2026-01-01 09:00:00", repeat="daily")
    store.mark_fired(rid, delivered=True, now=_dt("2026-01-01 09:00:05"))
    row = store.get(rid)
    assert row["status"] == "active"
    assert row["remind_at"] == "2026-01-02 09:00:00"
    assert len(store.list_active(1, guild_id=10)) == 1


def test_store_mark_fired_records_undelivered(tmp_path) -> None:
    store = ReminderStore(str(tmp_path / "r.db"))
    rid = store.create(user_id=1, guild_id=10, text="no dm", remind_at="2026-01-01 00:00:00")
    store.mark_fired(rid, delivered=False, now=_dt("2026-01-01 00:00:05"))
    row = store.get(rid)
    assert row["status"] == "done"
    assert row["delivered_at"] is None


def test_store_due_is_ordered_and_limited(tmp_path) -> None:
    store = ReminderStore(str(tmp_path / "r.db"))
    store.create(user_id=1, guild_id=10, text="later", remind_at="2026-01-02 00:00:00")
    store.create(user_id=1, guild_id=10, text="earlier", remind_at="2026-01-01 00:00:00")
    due = store.due(now="2026-01-05 00:00:00", limit=1)
    assert len(due) == 1
    assert due[0]["text"] == "earlier"


def test_limits_are_sane() -> None:
    assert MAX_ACTIVE_PER_USER >= 10


def test_bot_registers_reminder_group_and_permissions() -> None:
    import bot as bot_module
    from core.bot_constants import COMMAND_PERMISSION_METADATA

    group = bot_module.bot.tree.get_command("reminder")
    assert group is not None
    assert {command.name for command in group.commands} == {"add", "list", "cancel"}
    for key in ("reminder_add", "reminder_list", "reminder_cancel"):
        assert COMMAND_PERMISSION_METADATA[key]["default_policy"] == "public"
    assert hasattr(bot_module.bot, "reminder_loop")
