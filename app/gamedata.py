"""Shared refresh control for the game databases (Palworld, Once Human).

Both game modules own their own ingest; this module owns the *when*:

- a cheap upstream probe (``source.upstream_marker()``) that answers "did the game
  data change?" without downloading anything big,
- a policy (auto refresh on/off, probe interval, maximum index age),
- the decision logic used by the bot loop, the slash commands and the web GUI, so
  all three surfaces agree on what "refresh" means.

Modes:
- ``auto``   – probe upstream, rebuild only if it changed or the index is older than max_age
- ``check``  – probe upstream and report, never rebuild
- ``full``   – re-download everything and rebuild the index now

Pure stdlib: no Discord or Flask imports, so it is unit-testable and reusable.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

MODES: tuple[str, ...] = ("auto", "check", "full")
Mode = Literal["auto", "check", "full"]

DEFAULT_CHECK_MINUTES = 60
DEFAULT_MAX_AGE_DAYS = 7
DEFAULT_AUTO_REFRESH = True


class GameDataSource(Protocol):
    """What a game database must provide to be managed here."""

    def stats(self) -> dict: ...
    def refresh(self, *, force: bool = False, max_age: int = ...) -> dict: ...
    def upstream_marker(self) -> str: ...


@dataclass
class RefreshPolicy:
    auto_refresh: bool = DEFAULT_AUTO_REFRESH
    check_minutes: int = DEFAULT_CHECK_MINUTES
    max_age_days: int = DEFAULT_MAX_AGE_DAYS

    @property
    def max_age_seconds(self) -> int:
        return max(60, int(self.max_age_days) * 86400)

    @property
    def check_seconds(self) -> int:
        return max(60, int(self.check_minutes) * 60)


def policy_from_env(environ: dict[str, str] | None = None) -> RefreshPolicy:
    env = environ if environ is not None else os.environ

    def flag(name: str, default: bool) -> bool:
        raw = str(env.get(name, "")).strip().lower()
        if not raw:
            return default
        return raw in {"1", "true", "yes", "on"}

    def number(name: str, default: int) -> int:
        try:
            value = int(str(env.get(name, "")).strip())
        except (TypeError, ValueError):
            return default
        return value if value > 0 else default

    return RefreshPolicy(
        auto_refresh=flag("GAME_DATA_AUTO_REFRESH", DEFAULT_AUTO_REFRESH),
        check_minutes=number("GAME_DATA_CHECK_MINUTES", DEFAULT_CHECK_MINUTES),
        max_age_days=number("GAME_DATA_MAX_AGE_DAYS", DEFAULT_MAX_AGE_DAYS),
    )


@dataclass
class GameEntry:
    """One managed game dataset."""

    key: str
    label: str
    emoji: str
    source: Any
    commands: tuple[str, ...] = ()
    last_marker: str = ""
    last_action: str = "never"
    last_result: str = ""
    last_run_at: float = 0.0
    history: list[dict] = field(default_factory=list)


class GameDataRegistry:
    """Coordinates probes, staleness decisions and refresh runs for every game."""

    def __init__(self, policy: RefreshPolicy | None = None) -> None:
        self.policy = policy or policy_from_env()
        self.entries: dict[str, GameEntry] = {}

    def register(self, entry: GameEntry) -> None:
        self.entries[entry.key] = entry

    def get(self, key: str) -> GameEntry | None:
        needle = str(key).strip().casefold()
        for entry in self.entries.values():
            if entry.key == needle or entry.label.casefold() == needle:
                return entry
        return None

    def seed(self) -> None:
        """Load the last known upstream marker from each index after a restart."""
        for entry in self.entries.values():
            try:
                stats = entry.source.stats()
            except Exception:  # noqa: BLE001
                continue
            marker = str(stats.get("upstream_marker") or "")
            if marker:
                entry.last_marker = marker

    # ------------------------------------------------------------------ status

    def snapshot(self, entry: GameEntry) -> dict:
        stats = entry.source.stats() if entry.source else {}
        collected = int(stats.get("collected_at") or stats.get("synced_at") or 0)
        return {
            "key": entry.key,
            "label": entry.label,
            "emoji": entry.emoji,
            "ready": bool(stats.get("ready")),
            "counts": {
                k: v
                for k, v in stats.items()
                if isinstance(v, int) and not isinstance(v, bool) and k not in {"collected_at", "synced_at", "pages_seen"}
            },
            "extra": {
                k: v
                for k, v in stats.items()
                if k in {"game_version", "entities", "kinds", "pages_seen", "latest_revision", "upstream_marker"}
            },
            "synced_at": collected,
            "age_seconds": int(time.time() - collected) if collected else None,
            "stale": bool(collected and (time.time() - collected) > self.policy.max_age_seconds),
            "last_action": entry.last_action,
            "last_result": entry.last_result,
            "last_run": entry.last_run_at,
            "upstream_known": entry.last_marker,
            "commands": entry.commands,
        }

    def overview(self) -> list[dict]:
        return [self.snapshot(entry) for entry in self.entries.values()]

    # ------------------------------------------------------------------ actions

    def check(self, entry: GameEntry) -> dict:
        """Probe upstream and compare with the indexed marker. Never downloads the dataset."""
        marker = ""
        error = ""
        try:
            marker = str(entry.source.upstream_marker() or "")
        except Exception as exc:  # noqa: BLE001 - probes must not break the caller
            error = f"{type(exc).__name__}: {exc}"
        changed = bool(marker and entry.last_marker and marker != entry.last_marker)
        snapshot = self.snapshot(entry)
        result = {
            "action": "check",
            "game": entry.key,
            "marker": marker,
            "previous": entry.last_marker,
            "changed": changed,
            "error": error,
            "stale": snapshot["stale"],
            "age_seconds": snapshot["age_seconds"],
        }
        if marker:
            entry.last_marker = marker
        entry.last_action = "check"
        entry.last_result = "changed" if changed else ("error" if error else "current")
        entry.last_run_at = time.time()
        self._record(entry, result)
        return result

    def refresh(self, entry: GameEntry, mode: str = "auto") -> dict:
        """Run a refresh for one game using ``auto``/``check``/``full`` semantics."""
        mode = mode if mode in MODES else "auto"
        if mode == "check":
            return self.check(entry)
        if mode == "full":
            outcome = entry.source.refresh(force=True)
            result = {"action": "full", "game": entry.key, "outcome": outcome}
            self._finish(entry, result, refreshed=outcome.get("status") in {"ok", "fresh"})
            return result
        # auto: rebuild when upstream moved or the index aged out
        probe = self.check(entry)
        snapshot = self.snapshot(entry)
        needs = bool(probe["changed"] or snapshot["stale"] or not snapshot["ready"])
        if not needs:
            result = {"action": "auto", "game": entry.key, "skipped": True, "reason": "upstream unchanged", "probe": probe}
            entry.last_action = "auto"
            entry.last_result = "skipped"
            entry.last_run_at = time.time()
            self._record(entry, result)
            return result
        reason = "upstream changed" if probe["changed"] else ("index older than policy" if snapshot["stale"] else "index missing")
        outcome = entry.source.refresh(force=bool(probe["changed"]))
        result = {"action": "auto", "game": entry.key, "reason": reason, "outcome": outcome, "probe": probe}
        self._finish(entry, result, refreshed=outcome.get("status") in {"ok", "fresh"})
        return result

    def refresh_all(self, mode: str = "auto") -> list[dict]:
        return [self.refresh(entry, mode=mode) for entry in self.entries.values()]

    def _finish(self, entry: GameEntry, result: dict, *, refreshed: bool) -> None:
        entry.last_action = result["action"]
        entry.last_result = "ok" if refreshed else "error"
        entry.last_run_at = time.time()
        outcome = result.get("outcome") or {}
        if outcome.get("error"):
            entry.last_result = f"error: {outcome['error']}"
        marker = ""
        try:
            marker = str(entry.source.upstream_marker() or "")
        except Exception:  # noqa: BLE001
            marker = ""
        if marker:
            entry.last_marker = marker
        self._record(entry, result)

    def _record(self, entry: GameEntry, result: dict) -> None:
        entry.history.append(
            {
                "at": int(time.time()),
                "action": result.get("action"),
                "result": entry.last_result,
                "reason": result.get("reason") or result.get("changed") or "",
            }
        )
        del entry.history[:-8]


# ---------------------------------------------------------------------- rendering


def format_snapshot(snapshot: dict, policy: RefreshPolicy) -> str:
    label = f"{snapshot['emoji']} **{snapshot['label']}**"
    if not snapshot["ready"]:
        return f"{label}: not indexed yet ({snapshot.get('counts') or 'pending'}). Auto refresh: {'on' if policy.auto_refresh else 'off'}"
    bits = []
    for key, value in sorted(snapshot["counts"].items()):
        if isinstance(value, int):
            bits.append(f"{key} {value:,}")
    extra = snapshot.get("extra") or {}
    version = extra.get("game_version") or extra.get("latest_revision") or ""
    age = snapshot.get("age_seconds")
    lines = [f"{label}: " + (f"{version} · " if version else "") + ", ".join(bits[:8])]
    lines.append(
        "Indexed {when} ago{stale}".format(
            when=_human_age(age) if age is not None else "unknown",
            stale=" · **stale**" if snapshot.get("stale") else "",
        )
    )
    lines.append(f"Last refresh action: {snapshot['last_action']} → {snapshot['last_result'] or '—'}")
    marker = str(snapshot.get("upstream_known") or "").strip('"')
    if marker:
        lines.append(f"Upstream marker: `{marker[:60]}`")
    return "\n".join(lines)


def format_overview(registry: GameDataRegistry) -> str:
    policy = registry.policy
    lines = [
        "🔄 **Game data refresh**",
        f"Auto refresh: {'on' if policy.auto_refresh else 'off'} · check every {policy.check_minutes} min · max index age {policy.max_age_days} days",
    ]
    for snapshot in registry.overview():
        lines.append("")
        lines.append(format_snapshot(snapshot, policy))
    return "\n".join(lines)[:1950]


def _human_age(seconds: float | None) -> str:
    if seconds is None:
        return "unknown"
    value = max(0, int(seconds))
    if value < 90:
        return f"{value}s"
    if value < 5400:
        return f"{value // 60} min"
    if value < 172800:
        return f"{value // 3600} h"
    return f"{value // 86400} d"
