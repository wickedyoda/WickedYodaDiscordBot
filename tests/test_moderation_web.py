"""Web admin moderation console: temp bans, voice actions, stats, cases, bans."""

from __future__ import annotations

import re

from app.moderation_ext import get_store as get_moderation_store
from webui.app import create_app


def _bot_snapshot() -> dict:
    return {"bot_name": "Test Bot", "guild_id": 123, "latency_ms": 10, "commands_synced": 87}


def _csrf(body: bytes) -> str:
    match = re.search(r'<meta name="csrf-token" content="([^"]+)"', body.decode("utf-8", errors="ignore"))
    assert match is not None
    return match.group(1)


def _login(client) -> str:
    response = client.post("/login", data={"username": "admin@example.com", "password": "TestPass123!"}, follow_redirects=True)
    assert response.status_code == 200
    return _csrf(response.data)


def _make_app(tmp_path, monkeypatch, **callbacks):
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_USERNAME", "admin@example.com")
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_PASSWORD", "TestPass123!")

    def get_managed_guilds() -> list[dict]:
        return [{"id": 123, "name": "Test Guild"}]

    def get_discord_catalog(_guild_id: int) -> dict:
        return {
            "ok": True,
            "members_intent_enabled": True,
            "members": [{"id": "42", "name": "Alice", "username": "alice"}],
            "roles": [],
            "channels": [],
        }

    db_path = str(tmp_path / "actions.db")
    app = create_app(
        db_path,
        _bot_snapshot,
        get_managed_guilds=get_managed_guilds,
        get_discord_catalog=get_discord_catalog,
        **callbacks,
    )
    return app, db_path


def test_moderation_web_routes_registered(tmp_path):
    app = create_app(str(tmp_path / "web.db"), lambda: {})
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    for path in (
        "/admin/moderation",
        "/admin/moderation/cases",
        "/admin/moderation/cases/export",
        "/admin/moderation/tempban",
        "/admin/moderation/tempban/lift",
        "/admin/moderation/voice",
    ):
        assert path in rules


def test_moderation_page_renders_new_sections(tmp_path, monkeypatch) -> None:
    app, db_path = _make_app(
        tmp_path,
        monkeypatch,
        list_bans=lambda guild_id, limit: {"ok": True, "bans": [{"id": 99, "name": "banned#0001", "reason": "raid"}]},
    )
    store = get_moderation_store(db_path)
    store.create_case(
        guild_id=123,
        action="tempban",
        target_id=42,
        target_name="Alice",
        moderator_name="mod@example.com",
        reason="spam",
        duration_minutes=60,
    )
    store.create_case(
        guild_id=123, action="kick", target_id=43, target_name="Bob", moderator_id=7, moderator_name="DiscordMod", reason="rule 1"
    )
    store.add_temp_ban(
        guild_id=123,
        user_id=42,
        user_name="Alice",
        reason="spam",
        moderator_name="mod@example.com",
        case_number=1,
        expires_at="2099-01-01 00:00:00",
    )

    client = app.test_client()
    _login(client)
    response = client.get("/admin/moderation?guild_id=123")

    assert response.status_code == 200
    data = response.data
    assert b"Temporary Bans" in data
    assert b"Alice" in data
    assert b"2099-01-01 00:00:00" in data
    assert b"Lift" in data
    assert b"Voice Moderation" in data
    assert b"Moderator Activity" in data
    assert b"kick" in data
    assert "tempban ×1".encode() in data
    assert b"DiscordMod" in data
    assert b"Recent Cases" in data
    assert b"View all cases" in data
    assert b"banned#0001" in data
    assert b"raid" in data


def test_tempban_route_calls_callback(tmp_path, monkeypatch) -> None:
    calls: list[tuple] = []

    def tempban_member(actor, guild_id, member_id, duration, reason):
        calls.append((actor, guild_id, member_id, duration, reason))
        return {"ok": True, "message": "Temporarily banned Alice"}

    app, _ = _make_app(tmp_path, monkeypatch, tempban_member=tempban_member)
    client = app.test_client()
    token = _login(client)
    response = client.post(
        "/admin/moderation/tempban",
        data={"guild_id": "123", "member_id": "42", "duration": "7d", "reason": "spam"},
        headers={"X-CSRF-Token": token},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert calls == [("admin@example.com", 123, 42, "7d", "spam")]
    assert b"Temporarily banned Alice" in response.data


def test_tempban_route_rejects_bad_input(tmp_path, monkeypatch) -> None:
    calls: list[tuple] = []
    app, _ = _make_app(tmp_path, monkeypatch, tempban_member=lambda *args: calls.append(args) or {"ok": True})
    client = app.test_client()
    token = _login(client)
    response = client.post(
        "/admin/moderation/tempban",
        data={"guild_id": "123", "member_id": "42", "duration": ""},
        headers={"X-CSRF-Token": token},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert calls == []


def test_lift_tempban_route_calls_callback(tmp_path, monkeypatch) -> None:
    calls: list[tuple] = []

    def lift_tempban(actor, guild_id, user_id):
        calls.append((actor, guild_id, user_id))
        return {"ok": True, "message": "Lifted the temporary ban"}

    app, _ = _make_app(tmp_path, monkeypatch, lift_tempban=lift_tempban)
    client = app.test_client()
    token = _login(client)
    response = client.post(
        "/admin/moderation/tempban/lift",
        data={"guild_id": "123", "user_id": "42"},
        headers={"X-CSRF-Token": token},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert calls == [("admin@example.com", 123, 42)]
    assert b"Lifted the temporary ban" in response.data


def test_voice_route_calls_callback(tmp_path, monkeypatch) -> None:
    calls: list[tuple] = []

    def voice_action(actor, guild_id, member_id, action, reason):
        calls.append((actor, guild_id, member_id, action, reason))
        return {"ok": True, "message": "voicekick applied to Alice"}

    app, _ = _make_app(tmp_path, monkeypatch, voice_action=voice_action)
    client = app.test_client()
    token = _login(client)
    response = client.post(
        "/admin/moderation/voice",
        data={"guild_id": "123", "member_id": "42", "action": "voicekick", "reason": "spam"},
        headers={"X-CSRF-Token": token},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert calls == [("admin@example.com", 123, 42, "voicekick", "spam")]
    assert b"voicekick applied to Alice" in response.data


def test_voice_route_rejects_unknown_action(tmp_path, monkeypatch) -> None:
    calls: list[tuple] = []
    app, _ = _make_app(tmp_path, monkeypatch, voice_action=lambda *args: calls.append(args) or {"ok": True})
    client = app.test_client()
    token = _login(client)
    response = client.post(
        "/admin/moderation/voice",
        data={"guild_id": "123", "member_id": "42", "action": "nuke"},
        headers={"X-CSRF-Token": token},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert calls == []
