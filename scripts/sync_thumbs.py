#!/usr/bin/env python3
"""Backfill the local thumbnail cache without re-downloading the wiki dumps.

Usage:
    python scripts/sync_thumbs.py            # every wiki game with pending images
    python scripts/sync_thumbs.py r6s skyrim # just those games

Reads the same storage directory the bot uses (``DATA_DIR/storage``), needs the
game indexes to exist already, and only fetches thumbnails still marked pending.
Exits non-zero if any requested game could not be synced.
"""

from __future__ import annotations

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import thumbs  # noqa: E402
from app.wikigame import DATABASE_SPECS, build_databases  # noqa: E402


def main(argv: list[str]) -> int:
    base_dir = os.path.join(os.environ.get("DATA_DIR", "/app/data"), "storage")
    wanted = [arg.strip().lower() for arg in argv if arg.strip()]
    known = {spec.key for spec in DATABASE_SPECS}
    unknown = [key for key in wanted if key not in known]
    if unknown:
        print(f"unknown game(s): {', '.join(unknown)} — choose from {', '.join(sorted(known))}")
        return 2
    dbs = build_databases(base_dir)
    failures = 0
    for key, db in dbs.databases.items():
        if wanted and key not in wanted:
            continue
        if not db.ready():
            print(f"{key}: index missing, skipped")
            continue
        started = time.time()
        result = thumbs.sync_thumbnails(db)
        print(
            f"{key}: stored {result.get('stored', 0)} missing {result.get('missing', 0)} "
            f"cached {result.get('cached', 0)} ({time.time() - started:.1f}s)"
        )
        if result.get("status") not in {"ok", "disabled"}:
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
