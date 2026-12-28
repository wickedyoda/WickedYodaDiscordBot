"""Shared game-data refresh policy: probes, staleness, modes, overview rendering."""

from __future__ import annotations

import time

import pytest

from app.gamedata import GameDataRegistry, GameEntry, RefreshPolicy, format_overview, format_snapshot, policy_from_env


class FakeSource:
    def __init__(self, *, marker: str = "v1", synced_at: int | None = None, ready: bool = True, fail: bool = False) -> None:
        self.marker = marker
        self.synced_at = synced_at if synced_at is not None else int(time.time())
        self.ready = ready
        self.fail = fail
        self.calls: list[bool] = []
        self.probe_errors = 0

    def stats(self) -> dict:
        if not self.ready:
            return {"ready": False, "status": "pending"}
        return {
            "ready": True,
            "synced_at": self.synced_at,
            "game_version": "1.1",
            "upstream_marker": self.marker,
            "pals": 333,
            "items": 1613,
        }

    def refresh(self, *, force: bool = False, max_age: int = 604800) -> dict:  # noqa: ARG002
        self.calls.append(force)
        if self.fail:
            return {"status": "error", "error": "upstream offline"}
        self.synced_at = int(time.time())
        return {"status": "ok", **self.stats()}

    def upstream_marker(self) -> str:
        return self.marker


def _registry(source: FakeSource, **policy) -> GameDataRegistry:
    registry = GameDataRegistry(RefreshPolicy(**policy))
    registry.register(GameEntry(key="palworld", label="Palworld", emoji="🐾", source=source))
    return registry


def test_policy_defaults_and_env_overrides(monkeypatch) -> None:
    monkeypatch.delenv("GAME_DATA_AUTO_REFRESH", raising=False)
    monkeypatch.delenv("GAME_DATA_CHECK_MINUTES", raising=False)
    monkeypatch.delenv("GAME_DATA_MAX_AGE_DAYS", raising=False)
    policy = policy_from_env()
    assert policy.auto_refresh is True
    assert policy.check_minutes == 60
    assert policy.max_age_days == 7
    assert policy.check_seconds == 3600
    assert policy.max_age_seconds == 7 * 86400

    monkeypatch.setenv("GAME_DATA_AUTO_REFRESH", "false")
    monkeypatch.setenv("GAME_DATA_CHECK_MINUTES", "15")
    monkeypatch.setenv("GAME_DATA_MAX_AGE_DAYS", "30")
    policy = policy_from_env()
    assert policy.auto_refresh is False
    assert policy.check_minutes == 15
    assert policy.max_age_days == 30
    assert policy.check_seconds == 900

    monkeypatch.setenv("GAME_DATA_AUTO_REFRESH", "yes")
    monkeypatch.setenv("GAME_DATA_CHECK_MINUTES", "junk")
    monkeypatch.setenv("GAME_DATA_MAX_AGE_DAYS", "-5")
    policy = policy_from_env()
    assert policy.auto_refresh is True
    assert policy.check_minutes == 60  # invalid values fall back
    assert policy.max_age_days == 7


def test_registry_lookup_and_seed() -> None:
    source = FakeSource(marker="abc123")
    registry = _registry(source)
    assert registry.get("palworld") is not None
    assert registry.get("PALWORLD") is not None
    assert registry.get("nope") is None
    assert registry.seed() is None
    assert registry.get("palworld").last_marker == "abc123"


def test_check_detects_upstream_change() -> None:
    source = FakeSource(marker="v2")
    registry = _registry(source)
    registry.seed()  # learns v2
    source.marker = "v3"
    result = registry.check(registry.get("palworld"))
    assert result["changed"] is True
    assert result["marker"] == "v3" and result["previous"] == "v2"
    assert source.calls == []  # a check never rebuilds


def test_check_reports_probe_errors_without_raising() -> None:
    class Broken(FakeSource):
        def upstream_marker(self) -> str:
            raise RuntimeError("dns failure")

    registry = _registry(Broken())
    result = registry.check(registry.get("palworld"))
    assert result["error"]
    assert "dns failure" in result["error"]
    assert result["changed"] is False


def test_auto_refresh_skips_when_nothing_changed() -> None:
    source = FakeSource(marker="v1")
    registry = _registry(source)
    entry = registry.get("palworld")
    registry.seed()
    result = registry.refresh(entry, "auto")
    assert result["skipped"] is True
    assert "upstream unchanged" in result["reason"]
    assert source.calls == []


def test_auto_refresh_rebuilds_on_upstream_change() -> None:
    source = FakeSource(marker="v1")
    registry = _registry(source)
    entry = registry.get("palworld")
    registry.seed()
    source.marker = "v2"
    result = registry.refresh(entry, "auto")
    assert not result.get("skipped")
    assert result["reason"] == "upstream changed"
    assert source.calls == [True]  # forced re-download


def test_auto_refresh_rebuilds_when_stale_or_missing() -> None:
    old = FakeSource(marker="v1", synced_at=int(time.time()) - 40 * 86400)
    registry = _registry(old, max_age_days=7)
    registry.seed()
    result = registry.refresh(registry.get("palworld"), "auto")
    assert result["reason"] == "index older than policy"
    assert old.calls == [False]  # TTL refresh may reuse cached raw data

    missing = FakeSource(marker="v1", ready=False)
    registry2 = _registry(missing)
    result2 = registry2.refresh(registry2.get("palworld"), "auto")
    assert result2["reason"] == "index missing"
    assert missing.calls == [False]


def test_full_refresh_forces_and_records_history() -> None:
    source = FakeSource()
    registry = _registry(source)
    entry = registry.get("palworld")
    result = registry.refresh(entry, "full")
    assert result["action"] == "full"
    assert source.calls == [True]
    assert entry.last_result == "ok"
    assert entry.history[-1]["action"] == "full"


def test_full_refresh_error_is_recorded() -> None:
    source = FakeSource(fail=True)
    registry = _registry(source)
    entry = registry.get("palworld")
    result = registry.refresh(entry, "full")
    assert result["outcome"]["status"] == "error"
    assert entry.last_result.startswith("error:")
    snapshot = registry.snapshot(entry)
    assert snapshot["ready"] is True  # the old index still serves commands


def test_unknown_mode_falls_back_to_auto() -> None:
    source = FakeSource()
    registry = _registry(source)
    entry = registry.get("palworld")
    registry.seed()
    result = registry.refresh(entry, "banana")
    assert result["action"] == "auto"


def test_refresh_all_covers_every_game() -> None:
    registry = GameDataRegistry(RefreshPolicy())
    first, second = FakeSource(), FakeSource()
    registry.register(GameEntry(key="palworld", label="Palworld", emoji="🐾", source=first))
    registry.register(GameEntry(key="oncehuman", label="Once Human", emoji="🧟", source=second))
    results = registry.refresh_all(mode="full")
    assert [r["game"] for r in results] == ["palworld", "oncehuman"]
    assert first.calls and second.calls


def test_snapshot_and_overview_render() -> None:
    source = FakeSource(marker="v9", synced_at=int(time.time()) - 7200)
    registry = _registry(source)
    registry.seed()  # learns the indexed upstream marker
    snapshot = registry.snapshot(registry.get("palworld"))
    assert snapshot["ready"] is True
    assert snapshot["counts"]["pals"] == 333
    assert snapshot["stale"] is False
    assert snapshot["extra"]["game_version"] == "1.1"
    text = format_snapshot(snapshot, registry.policy)
    assert "Palworld" in text and "1.1" in text
    assert "Upstream marker: `v9`" in text
    overview = format_overview(registry)
    assert "Game data refresh" in overview
    assert "Auto refresh: on" in overview
    assert "Palworld" in overview

    empty = format_snapshot({"ready": False, "label": "Once Human", "emoji": "🧟", "counts": {}}, registry.policy)
    assert "not indexed yet" in empty


def test_history_is_capped() -> None:
    source = FakeSource()
    registry = _registry(source)
    entry = registry.get("palworld")
    for _ in range(20):
        registry.refresh(entry, "full")
    assert len(entry.history) <= 8


@pytest.mark.parametrize("mode", ["auto", "check", "full"])
def test_modes_are_supported(mode: str) -> None:
    source = FakeSource()
    registry = _registry(source)
    entry = registry.get("palworld")
    registry.seed()
    result = registry.refresh(entry, mode)
    assert result["action"] == mode
