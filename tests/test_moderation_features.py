"""Second moderation pass: durations, temporary bans, moderator stats, voice moderation."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import pytest

from app.moderation_ext import (
    ModerationStore,
    format_duration,
    iso_after,
    parse_duration,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("30m", 1800),
        ("12h", 43200),
        ("7d", 604800),
        ("2w", 1209600),
        ("1d 12h", 129600),
        ("15 minutes", 900),
        ("2 hours 30 minutes", 9000),
        ("45s", 45),
        ("1D", 86400),
    ],
)
def test_parse_duration(text: str, expected: int) -> None:
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text", ["", None, "soon", "7d please", "0m", "-5d", "5x", "d7"])
def test_parse_duration_rejects_nonsense(text: str | None) -> None:
    assert parse_duration(text) is None


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (45, "45s"),
        (1800, "30m"),
        (90000, "1d 1h"),
        (604800, "1w"),
        (129600, "1d 12h"),
        (1209600, "2w"),
        (0, "0s"),
    ],
)
def test_format_duration(seconds: int, expected: str) -> None:
    assert format_duration(seconds) == expected


def test_iso_after_is_utc_text_comparable() -> None:
    start = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    assert iso_after(3600, start=start) == "2026-01-01 13:00:00"
    assert iso_after(7 * 86400, start=start) == "2026-01-08 12:00:00"


def test_store_temp_ban_lifecycle(tmp_path) -> None:
    store = ModerationStore(str(tmp_path / "mod.db"))
    ban_id = store.add_temp_ban(
        guild_id=1,
        user_id=42,
        user_name="user#1",
        reason="spam",
        moderator_id=7,
        moderator_name="mod",
        case_number=3,
        expires_at="2026-01-02 00:00:00",
    )
    active = store.get_active_temp_ban(1, 42)
    assert active is not None and active["id"] == ban_id
    assert store.list_temp_bans(1)[0]["reason"] == "spam"

    # Not yet due.
    assert store.due_temp_bans(now="2026-01-01 23:59:59") == []
    due = store.due_temp_bans(now="2026-01-02 00:00:00")
    assert len(due) == 1 and due[0]["user_id"] == 42

    assert store.resolve_temp_ban(ban_id, resolution="expired") is True
    assert store.resolve_temp_ban(ban_id) is False  # already resolved
    assert store.get_active_temp_ban(1, 42) is None
    assert store.list_temp_bans(1) == []


def test_store_cancel_temp_ban_marks_lifted(tmp_path) -> None:
    store = ModerationStore(str(tmp_path / "mod.db"))
    store.add_temp_ban(guild_id=1, user_id=42, expires_at="2099-01-01 00:00:00")
    assert store.cancel_temp_ban(1, 42, resolution="lifted_by_moderator") is True
    assert store.get_active_temp_ban(1, 42) is None
    assert store.cancel_temp_ban(1, 42) is False


def test_moderator_stats_groups_by_moderator_and_action(tmp_path) -> None:
    store = ModerationStore(str(tmp_path / "mod.db"))
    store.create_case(guild_id=1, action="kick", moderator_id=7, moderator_name="alice", target_id=1)
    store.create_case(guild_id=1, action="ban", moderator_id=7, moderator_name="alice", target_id=2)
    store.create_case(guild_id=1, action="warn", moderator_id=8, moderator_name="bob", target_id=3)
    store.create_case(guild_id=1, action="automod", moderator_name="automod", target_id=4)  # no id, has a name
    store.create_case(guild_id=1, action="note", target_id=5)  # no id and no name → excluded

    rows = store.moderator_stats(1)
    by_key = {(row["moderator_id"], row["action"]): row["total"] for row in rows}
    assert by_key[(7, "kick")] == 1
    assert by_key[(7, "ban")] == 1
    assert by_key[(8, "warn")] == 1
    assert by_key[(0, "automod")] == 1  # web/system actions without a Discord id stay in the tally
    assert all(row["moderator_id"] is not None for row in rows)


def test_bot_registers_the_new_moderation_commands() -> None:
    import bot as bot_module
    from core.bot_constants import COMMAND_PERMISSION_METADATA

    expected = [
        "tempban",
        "banlist",
        "voicekick",
        "voicemute",
        "voiceunmute",
        "voicedeafen",
        "voiceundeafen",
        "modstats",
        "userinfo",
    ]
    tree_names = {command.name for command in bot_module.bot.tree.get_commands()}
    for name in expected:
        assert name in tree_names, name
        assert COMMAND_PERMISSION_METADATA[name]["default_policy"] == "moderator"
    assert hasattr(bot_module.bot, "tempban_sweeper_loop")


def test_parse_duration_is_linear_on_long_digit_runs() -> None:
    start = time.perf_counter()
    assert parse_duration("0" * 20000) is None
    assert parse_duration("9" * 3000 + "d") == 86400 * int("9" * 3000)
    assert time.perf_counter() - start < 1.0
