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

import json
import os
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from app import cardfmt

MODES: tuple[str, ...] = ("auto", "check", "full")
Mode = Literal["auto", "check", "full"]

DEFAULT_CHECK_MINUTES = 60
DEFAULT_MAX_AGE_DAYS = 7
DEFAULT_AUTO_REFRESH = True
DEFAULT_MONTHLY_REBUILD = True
DEFAULT_TIMEZONE = "America/Chicago"


def _local_tz() -> Any:
    """Local calendar for the monthly rebuild (Sir's timezone by default)."""
    name = os.environ.get("GAME_DATA_TIMEZONE", DEFAULT_TIMEZONE) or DEFAULT_TIMEZONE
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception:  # noqa: BLE001 - no tz database: fall back to UTC
        return UTC


def monthly_period(now: float | None = None) -> str:
    """``YYYY-MM`` in the configured local timezone."""
    moment = datetime.fromtimestamp(now if now is not None else time.time(), tz=_local_tz())
    return moment.strftime("%Y-%m")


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
    monthly_rebuild: bool = DEFAULT_MONTHLY_REBUILD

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
        monthly_rebuild=flag("GAME_DATA_MONTHLY_REBUILD", DEFAULT_MONTHLY_REBUILD),
    )


@dataclass
class GameEntry:
    """One managed game dataset."""

    key: str
    label: str
    emoji: str
    source: GameDataSource
    commands: tuple[str, ...] = ()
    shared_with: str = ""
    note: str = ""
    last_marker: str = ""
    last_action: str = "never"
    last_result: str = ""
    last_run_at: float = 0.0
    history: list[dict] = field(default_factory=list)


class GameDataRegistry:
    """Coordinates probes, staleness decisions and refresh runs for every game."""

    def __init__(self, policy: RefreshPolicy | None = None, state_path: str | None = None) -> None:
        self.policy = policy or policy_from_env()
        self.entries: dict[str, GameEntry] = {}
        self.state_path = state_path
        self._monthly: dict[str, str] = {}
        self._load_state()

    # ------------------------------------------------------------------ state

    def _load_state(self) -> None:
        if not self.state_path:
            return
        try:
            with open(self.state_path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return
        if isinstance(data, dict) and isinstance(data.get("monthly"), dict):
            self._monthly = {str(key): str(value) for key, value in data["monthly"].items()}

    def _save_state(self) -> None:
        if not self.state_path:
            return
        try:
            os.makedirs(os.path.dirname(self.state_path) or ".", exist_ok=True)
            with open(self.state_path, "w", encoding="utf-8") as handle:
                json.dump({"monthly": self._monthly}, handle)
        except OSError:
            pass

    def monthly_due(self, entry: GameEntry, now: float | None = None) -> bool:
        """True once per calendar month (local time) until the game has been rebuilt."""
        if not self.policy.monthly_rebuild or entry.shared_with:
            return False
        return self._monthly.get(entry.key) != monthly_period(now)

    def _mark_monthly(self, entry: GameEntry) -> None:
        period = monthly_period()
        if self._monthly.get(entry.key) != period:
            self._monthly[entry.key] = period
            self._save_state()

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
            # A ready index that predates the monthly tracker was built this month:
            # record the period so a restart does not trigger nine full rebuilds at once.
            if stats.get("ready") and entry.key not in self._monthly:
                self._monthly[entry.key] = monthly_period()
        self._save_state()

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
            "shared_with": entry.shared_with,
            "note": entry.note,
            "monthly_due": self.monthly_due(entry),
            "monthly_period": monthly_period(),
            "monthly_rebuild": bool(self.policy.monthly_rebuild),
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
        if entry.shared_with:
            primary = self.get(entry.shared_with)
            if primary is None:
                result = {"action": mode, "game": entry.key, "error": f"shared source {entry.shared_with} is not registered"}
                self._finish(entry, result, refreshed=False)
                return result
            return self._mirror_shared(entry, primary, mode)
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
        monthly_due = self.monthly_due(entry) and bool(snapshot["ready"])
        needs = bool(probe["changed"] or snapshot["stale"] or not snapshot["ready"] or monthly_due)
        if not needs:
            result = {"action": "auto", "game": entry.key, "skipped": True, "reason": "upstream unchanged", "probe": probe}
            entry.last_action = "auto"
            entry.last_result = "skipped"
            entry.last_run_at = time.time()
            self._record(entry, result)
            return result
        reason = (
            "upstream changed"
            if probe["changed"]
            else "index missing"
            if not snapshot["ready"]
            else "monthly rebuild"
            if monthly_due
            else "index older than policy"
        )
        outcome = entry.source.refresh(force=bool(probe["changed"] or monthly_due))
        result = {"action": "auto", "game": entry.key, "reason": reason, "outcome": outcome, "probe": probe}
        self._finish(entry, result, refreshed=outcome.get("status") in {"ok", "fresh"})
        return result

    def refresh_all(self, mode: str = "auto") -> list[dict]:
        # Aliases mirror their primary, which is refreshed on its own pass.
        return [self.refresh(entry, mode=mode) for entry in self.entries.values() if not entry.shared_with]

    def _mirror_shared(self, entry: GameEntry, primary: GameEntry, mode: str) -> dict:
        """Refresh the shared source once, then copy its outcome onto the alias entry."""
        result = self.refresh(primary, mode=mode)
        entry.last_action = primary.last_action
        entry.last_result = primary.last_result
        entry.last_run_at = primary.last_run_at
        entry.last_marker = primary.last_marker
        entry.history.append(
            {
                "at": int(time.time()),
                "action": mode,
                "result": entry.last_result,
                "reason": f"shared with {primary.key}",
            }
        )
        del entry.history[:-8]
        return {**result, "game": entry.key, "shared_with": primary.key}

    def _finish(self, entry: GameEntry, result: dict, *, refreshed: bool) -> None:
        if refreshed:
            self._mark_monthly(entry)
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
    emoji = str(snapshot.get("emoji") or "🎮")
    if not snapshot["ready"]:
        return cardfmt.heading(
            str(snapshot["label"]), f"not indexed yet · auto refresh {'on' if policy.auto_refresh else 'off'}", emoji=emoji
        )
    extra = snapshot.get("extra") or {}
    version = str(extra.get("game_version") or extra.get("latest_revision") or "")
    age = snapshot.get("age_seconds")
    facts = [f"indexed {_human_age(age)} ago" if age is not None else "age unknown"]
    if snapshot.get("stale"):
        facts.append("**stale**")
    if version:
        facts.insert(0, version)
    blocks = [cardfmt.heading(str(snapshot["label"]), " · ".join(facts), emoji=emoji)]
    counts = snapshot.get("counts") or {}
    kinds = extra.get("kinds") if isinstance(extra.get("kinds"), dict) else {}
    bits: list[str] = []
    if kinds:
        bits.extend(f"{key} {int(value):,}" for key, value in sorted(kinds.items(), key=lambda kv: -int(kv[1] or 0)))
    else:
        bits.extend(f"{key} {value:,}" for key, value in sorted(counts.items()) if isinstance(value, int))
    if bits:
        blocks.append(cardfmt.chunked(bits, per_line=4))
    blocks.append(f"Last refresh: **{snapshot['last_action']}** → {snapshot['last_result'] or '—'}")
    marker = str(snapshot.get("upstream_known") or "").strip('"')
    if marker:
        blocks.append(f"Upstream marker: `{marker[:60]}`")
    if snapshot.get("shared_with"):
        blocks.append(f"Shared catalog with `{snapshot['shared_with']}`")
    elif snapshot.get("monthly_rebuild"):
        state = "**due**" if snapshot.get("monthly_due") else f"done for {snapshot.get('monthly_period')}"
        blocks.append(f"Monthly rebuild: {state} (automatic on the 1st)")
    return cardfmt.card(blocks)[:1950]


def format_overview(registry: GameDataRegistry) -> str:
    policy = registry.policy
    lines = [
        "🔄 **Game data refresh**",
        f"Auto refresh: {'on' if policy.auto_refresh else 'off'} · check every {policy.check_minutes} min"
        f" · max index age {policy.max_age_days} days · monthly rebuild: {'on the 1st' if policy.monthly_rebuild else 'off'}",
    ]
    for snapshot in registry.overview():
        lines.append("")
        lines.append(format_overview_line(snapshot))
    lines.append("")
    lines.append("Details: `/<game> status`, `/gamedata refresh game:<game> mode:<auto|check|full>`.")
    return "\n".join(lines)[:1950]


def format_overview_line(snapshot: dict) -> str:
    """One compact line per game, so nine datasets still fit in one Discord message."""
    label = f"{snapshot['emoji']} **{snapshot['label']}**"
    if not snapshot["ready"]:
        return f"{label} — not indexed yet"
    bits: list[str] = []
    extra = snapshot.get("extra") or {}
    kinds = extra.get("kinds") if isinstance(extra.get("kinds"), dict) else {}
    if kinds:
        top = sorted(kinds.items(), key=lambda kv: -int(kv[1] or 0))[:4]
        bits.append(", ".join(f"{key} {int(value):,}" for key, value in top))
    counts = snapshot.get("counts") or {}
    total = counts.get("entities") or counts.get("items")
    if total:
        bits.append(f"{int(total):,} total")
    age = snapshot.get("age_seconds")
    bits.append(f"{_human_age(age)} ago" if age is not None else "unknown age")
    if snapshot.get("stale"):
        bits.append("**stale**")
    if snapshot.get("monthly_due"):
        bits.append("monthly rebuild due")
    if snapshot.get("shared_with"):
        bits.append(f"shares {snapshot['shared_with']}")
    line = f"{label}: " + " · ".join(bits)
    line += f"\n   last: {snapshot['last_action']} → {snapshot['last_result'] or '—'}"
    return line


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
