"""Game data web callbacks and the /admin/gamedata page."""

from __future__ import annotations

import re
import time

import pytest

from core import web_gamedata


class FakeEntry:
    def __init__(self, key="palworld", label="Palworld", emoji="🐾") -> None:
        self.key = key
        self.label = label
        self.emoji = emoji
        self.last_action = "never"
        self.last_result = ""
        self.history: list[dict] = []


class FakeRegistry:
    def __init__(self, *, fail_check: bool = False) -> None:
        self.entry = FakeEntry()
        self.other = FakeEntry("oncehuman", "Once Human", "🧟")
        self.entries = {self.entry.key: self.entry, self.other.key: self.other}
        self.policy = type("P", (), {"auto_refresh": True, "check_minutes": 60, "max_age_days": 7, "monthly_rebuild": True})()
        self.fail_check = fail_check
        self.refresh_calls: list[tuple[str, str]] = []

    def get(self, key: str):
        return self.entries.get(str(key).casefold())

    def overview(self) -> list[dict]:
        return [{"key": entry.key, "label": entry.label, "ready": True} for entry in self.entries.values()]

    def refresh(self, entry, mode: str):  # noqa: ANN001
        self.refresh_calls.append((entry.key, mode))
        if mode == "check":
            if self.fail_check:
                return {"action": "check", "changed": False, "marker": "", "error": "dns failure"}
            return {"action": "check", "changed": True, "marker": "v2", "previous": "v1"}
        return {"action": mode, "outcome": {"status": "ok"}}


@pytest.fixture()
def runtime():
    registry = FakeRegistry()
    actions: list[dict] = []
    scheduled: list[tuple[str, str]] = []

    def scheduler(game: str, mode: str) -> dict:
        scheduled.append((game, mode))
        return {"ok": True, "game": game, "queued": True}

    web_gamedata.configure_web_game_data(
        registry=registry,
        logger=__import__("logging").getLogger("test"),
        record_action_safe=lambda **kwargs: actions.append(kwargs),
        scheduler=scheduler,
    )
    yield registry, actions, scheduled
    web_gamedata.configure_web_game_data(
        registry=None,
        logger=__import__("logging").getLogger("test"),
        record_action_safe=None,
        scheduler=None,
    )


def test_status_snapshot_shape(runtime) -> None:
    registry, _, _ = runtime
    payload = web_gamedata.run_web_get_game_data()
    assert payload["ok"] is True
    assert [game["key"] for game in payload["games"]] == ["palworld", "oncehuman"]
    assert payload["policy"] == {"auto_refresh": True, "check_minutes": 60, "max_age_days": 7, "monthly_rebuild": True}


def test_callbacks_unconfigured_returns_error() -> None:
    web_gamedata.configure_web_game_data(registry=None, logger=None, record_action_safe=None, scheduler=None)
    assert web_gamedata.run_web_get_game_data()["ok"] is False
    assert "has not been configured" in web_gamedata.run_web_refresh_game_data("a@b.c", "palworld", "full")["error"]


def test_check_runs_inline(runtime) -> None:
    registry, actions, scheduled = runtime
    result = web_gamedata.run_web_refresh_game_data("admin@example.com", "palworld", "check")
    assert result["ok"] is True
    assert "upstream changed" in result["message"]
    assert registry.refresh_calls == [("palworld", "check")]
    assert scheduled == []  # nothing queued for a probe
    assert actions[0]["action"] == "gamedata_refresh_check"
    assert actions[0]["target"] == "Palworld"


def test_check_probe_failure(runtime) -> None:
    registry, _, _ = runtime
    registry.fail_check = True
    result = web_gamedata.run_web_refresh_game_data("admin@example.com", "palworld", "check")
    assert result["ok"] is False
    assert "dns failure" in result["message"]


def test_rebuilds_are_queued_not_blocking(runtime) -> None:
    registry, actions, scheduled = runtime
    for mode in ("auto", "full"):
        result = web_gamedata.run_web_refresh_game_data("admin@example.com", "oncehuman", mode)
        assert result["ok"] is True
        assert "started" in result["message"]
    assert scheduled == [("oncehuman", "auto"), ("oncehuman", "full")]
    assert [call for call in registry.refresh_calls] == []
    assert {action["action"] for action in actions} == {"gamedata_refresh_auto", "gamedata_refresh_full"}


def test_unknown_game_and_scheduler_rejection(runtime) -> None:
    _, actions, _ = runtime
    bad = web_gamedata.run_web_refresh_game_data("admin@example.com", "minecraft", "full")
    assert bad["ok"] is False and "minecraft" in bad["error"]
    assert actions == []


def test_invalid_mode_falls_back_to_auto(runtime) -> None:
    _, _, scheduled = runtime
    result = web_gamedata.run_web_refresh_game_data("admin@example.com", "palworld", "banana")
    assert result["ok"] is True
    assert scheduled == [("palworld", "auto")]


def test_queue_conflict_surfaces_error(runtime) -> None:
    registry, _, _ = runtime
    registry.get = lambda key: registry.entry

    def busy_scheduler(game: str, mode: str) -> dict:
        return {"ok": False, "error": "A refresh for Palworld is already running."}

    web_gamedata.configure_web_game_data(
        registry=registry,
        logger=__import__("logging").getLogger("test"),
        record_action_safe=lambda **kwargs: None,
        scheduler=busy_scheduler,
    )
    result = web_gamedata.run_web_refresh_game_data("admin@example.com", "palworld", "full")
    assert result["ok"] is False
    assert "already running" in result["error"]


# ---------------------------------------------------------------- web routes


def _csrf(body: bytes) -> str:
    match = re.search(r'<meta name="csrf-token" content="([^"]+)"', body.decode("utf-8", errors="ignore"))
    assert match is not None
    return match.group(1)


def _make_client(tmp_path, monkeypatch, **callbacks):
    from webui.app import create_app

    monkeypatch.setenv("WEB_ADMIN_DEFAULT_USERNAME", "admin@example.com")
    monkeypatch.setenv("WEB_ADMIN_DEFAULT_PASSWORD", "TestPass123!")
    app = create_app(
        str(tmp_path / "web.db"),
        lambda: {"bot_name": "Test Bot", "commands_synced": 91},
        get_managed_guilds=lambda: [{"id": 123, "name": "Test Guild"}],
        **callbacks,
    )
    app.config["TESTING"] = True
    client = app.test_client()
    response = client.post("/login", data={"username": "admin@example.com", "password": "TestPass123!"}, follow_redirects=True)
    assert response.status_code == 200
    return client, _csrf(response.data)


def test_gamedata_route_registered(tmp_path) -> None:
    from webui.app import create_app

    app = create_app(str(tmp_path / "web.db"), lambda: {})
    assert "/admin/gamedata" in {rule.rule for rule in app.url_map.iter_rules()}


def test_gamedata_page_renders_snapshots(tmp_path, monkeypatch) -> None:
    payload = {
        "ok": True,
        "games": [
            {
                "key": "palworld",
                "label": "Palworld",
                "emoji": "🐾",
                "ready": True,
                "counts": {"pals": 333, "items": 1613},
                "extra": {"game_version": "1.1", "kinds": {}},
                "age_seconds": 3600,
                "stale": False,
                "last_action": "auto",
                "last_result": "ok",
                "upstream_known": "etag-123",
                "commands": ("/palworld pal", "/palworld item"),
            },
            {
                "key": "oncehuman",
                "label": "Once Human",
                "emoji": "🧟",
                "ready": False,
                "counts": {},
                "extra": {},
                "age_seconds": None,
                "stale": False,
                "last_action": "never",
                "last_result": "",
                "upstream_known": "",
                "commands": ("/oncehuman deviation",),
            },
        ],
        "policy": {"auto_refresh": True, "check_minutes": 60, "max_age_days": 7},
        "history": {"palworld": [{"at": int(time.time()), "action": "auto", "result": "ok", "reason": "upstream changed"}]},
    }
    client, token = _make_client(
        tmp_path, monkeypatch, get_game_data=lambda: payload, refresh_game_data=lambda a, g, m: {"ok": True, "message": "queued"}
    )
    response = client.get("/admin/gamedata")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Game Data" in html
    assert "Palworld" in html and "Once Human" in html
    assert "333" in html  # record counts rendered
    assert "Full rebuild" in html
    assert "not indexed" in html


def test_gamedata_post_triggers_refresh(tmp_path, monkeypatch) -> None:
    calls: list[tuple[str, str, str]] = []

    def refresh_game_data(actor: str, game: str, mode: str) -> dict:
        calls.append((actor, game, mode))
        return {"ok": True, "message": "Palworld: full refresh started"}

    client, token = _make_client(
        tmp_path,
        monkeypatch,
        get_game_data=lambda: {"ok": True, "games": [], "policy": {}, "history": {}},
        refresh_game_data=refresh_game_data,
    )
    response = client.post("/admin/gamedata", data={"csrf_token": token, "game": "palworld", "mode": "full"}, follow_redirects=True)
    assert response.status_code == 200
    assert calls == [("admin@example.com", "palworld", "full")]
    assert "full refresh started" in response.get_data(as_text=True)


def test_gamedata_post_requires_csrf(tmp_path, monkeypatch) -> None:
    client, _ = _make_client(tmp_path, monkeypatch, get_game_data=lambda: {"ok": True, "games": [], "policy": {}, "history": {}})
    response = client.post("/admin/gamedata", data={"game": "palworld", "mode": "full"})
    assert response.status_code in (400, 403)


def test_gamedata_callback_missing_is_reported(tmp_path, monkeypatch) -> None:
    client, _ = _make_client(tmp_path, monkeypatch)
    response = client.get("/admin/gamedata")
    assert response.status_code == 200
    assert "not configured" in response.get_data(as_text=True) or "Game Data" in response.get_data(as_text=True)


def test_gamedata_game_route_registered(tmp_path) -> None:
    from webui.app import create_app

    app = create_app(str(tmp_path / "web.db"), lambda: {})
    assert "/admin/gamedata/<game_key>" in {rule.rule for rule in app.url_map.iter_rules()}


def test_gamedata_game_panel_renders(tmp_path, monkeypatch) -> None:
    payload = {
        "ok": True,
        "games": [
            {
                "key": "skyrim",
                "label": "The Elder Scrolls V: Skyrim",
                "emoji": "🗡️",
                "ready": True,
                "counts": {"entities": 3300, "pages_seen": 3500},
                "extra": {"kinds": {"weapon": 309, "quest": 344}},
                "age_seconds": 7200,
                "stale": False,
                "last_action": "auto",
                "last_result": "skipped",
                "upstream_known": "2026-12-01T00:00:00Z",
                "commands": ("/skyrim weapon", "/skyrim quest"),
                "monthly_rebuild": True,
                "monthly_due": False,
                "monthly_period": "2026-12",
                "note": "Skyrim pages carry a (Skyrim) suffix.",
            }
        ],
        "policy": {"auto_refresh": True, "check_minutes": 60, "max_age_days": 7, "monthly_rebuild": True},
        "history": {"skyrim": [{"at": int(time.time()), "action": "auto", "result": "skipped", "reason": "upstream unchanged"}]},
    }
    client, _ = _make_client(
        tmp_path, monkeypatch, get_game_data=lambda: payload, refresh_game_data=lambda a, g, m: {"ok": True, "message": "queued"}
    )
    response = client.get("/admin/gamedata/skyrim")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "The Elder Scrolls V: Skyrim — data control panel" in html
    assert "Records by kind" in html and "weapon" in html and "309" in html
    assert "Full rebuild" in html and "monthly done 2026-12" in html
    assert "/skyrim weapon &lt;name&gt;" in html


def test_gamedata_game_panel_unknown_key_is_404(tmp_path, monkeypatch) -> None:
    payload = {"ok": True, "games": [], "policy": {}, "history": {}}
    client, _ = _make_client(
        tmp_path, monkeypatch, get_game_data=lambda: payload, refresh_game_data=lambda a, g, m: {"ok": True}
    )
    assert client.get("/admin/gamedata/minecraft").status_code == 404
