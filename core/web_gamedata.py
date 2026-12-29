"""Web admin callbacks for game dataset refresh (Palworld, Once Human).

Mirrors core.web_moderation: the Flask thread calls these, work is scheduled on
the Discord bot loop, and every action is written to the admin action history.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

_REGISTRY: Any | None = None
_LOGGER: logging.Logger | None = None
_RECORD_ACTION_SAFE: Callable[..., None] | None = None
_SCHEDULER: Callable[[str, str], dict] | None = None

VALID_MODES = ("auto", "check", "full")


def configure_web_game_data(
    *,
    registry: Any,
    logger: logging.Logger,
    record_action_safe: Callable[..., None],
    scheduler: Callable[[str, str], dict],
) -> None:
    global _REGISTRY, _LOGGER, _RECORD_ACTION_SAFE, _SCHEDULER
    _REGISTRY = registry
    _LOGGER = logger
    _RECORD_ACTION_SAFE = record_action_safe
    _SCHEDULER = scheduler


def _require_runtime() -> tuple[Any, logging.Logger, Callable[..., None], Callable[[str, str], dict]]:
    if _REGISTRY is None or _LOGGER is None or _RECORD_ACTION_SAFE is None or _SCHEDULER is None:
        raise RuntimeError("Game data web runtime has not been configured.")
    return _REGISTRY, _LOGGER, _RECORD_ACTION_SAFE, _SCHEDULER


def run_web_get_game_data() -> dict:
    """Snapshot of every managed game dataset plus the active refresh policy."""
    try:
        registry, _, _, _ = _require_runtime()
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc), "games": [], "policy": {}}
    policy = registry.policy
    return {
        "ok": True,
        "games": registry.overview(),
        "policy": {
            "auto_refresh": policy.auto_refresh,
            "check_minutes": policy.check_minutes,
            "max_age_days": policy.max_age_days,
            "monthly_rebuild": policy.monthly_rebuild,
        },
        "history": {entry.key: entry.history for entry in registry.entries.values()},
    }


def run_web_refresh_game_data(actor_email: str, game: str, mode: str = "auto") -> dict:
    """Trigger a refresh. ``check`` runs inline (fast), rebuilds are queued on the bot loop."""
    try:
        registry, logger, record_action, scheduler = _require_runtime()
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}
    entry = registry.get(game)
    if entry is None:
        return {"ok": False, "error": f"Unknown game '{game}'."}
    selected = mode if mode in VALID_MODES else "auto"
    try:
        if selected == "check":
            result = registry.refresh(entry, "check")
            changed = bool(result.get("changed"))
            message = (
                f"{entry.label}: upstream changed — refresh with Auto or Full to rebuild."
                if changed
                else f"{entry.label}: upstream unchanged (marker {result.get('marker') or 'unknown'})."
            )
            if result.get("error"):
                message = f"{entry.label}: probe failed — {result['error']}"
            ok = not result.get("error")
        else:
            scheduled = scheduler(entry.key, selected)
            if not scheduled.get("ok"):
                return {"ok": False, "error": scheduled.get("error", "Could not queue the refresh.")}
            message = f"{entry.label}: {selected} refresh started — the page shows progress on reload."
            ok = True
    except Exception as exc:  # noqa: BLE001 - surface failures to the admin UI
        logger.exception("Game data refresh failed for %s (%s) via web admin: %s", game, selected, actor_email)
        return {"ok": False, "error": f"Refresh failed: {exc}"}
    record_action(
        action=f"gamedata_refresh_{selected}",
        status="success" if ok else "failed",
        moderator=str(actor_email or "web"),
        target=entry.label,
        reason=message[:400],
    )
    return {"ok": ok, "message": message, "game": entry.key, "mode": selected}
