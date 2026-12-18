"""Daily SQLite backups, kept in a backups folder next to the database.

One is made each day, and another before any database migration. See the README for how to restore one.
"""

import asyncio
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import DB_PATH, TIMEZONE

KEEP = 14
BACKUP_DIR = DB_PATH.parent / "backups"


def backup_now(label: str | None = None) -> Path | None:
    """Copy the database to backups/skycode-<label or today>.db. Returns the path, or None if no DB yet."""
    if not DB_PATH.exists():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    label = label or datetime.now(ZoneInfo(TIMEZONE)).date().isoformat()
    dest = BACKUP_DIR / f"skycode-{label}.db"
    tmp = dest.with_suffix(".tmp")
    src = sqlite3.connect(DB_PATH)
    out = sqlite3.connect(tmp)
    try:
        src.backup(out)
    finally:
        out.close()
        src.close()
    tmp.replace(dest)
    prune()
    return dest


def prune():
    daily = sorted(BACKUP_DIR.glob("skycode-????-??-??.db"))
    for old in daily[:-KEEP]:
        old.unlink(missing_ok=True)
    # Keep only the newest few of these.
    for pattern in ("skycode-premigration-*.db", "skycode-manual-*.db"):
        for old in sorted(BACKUP_DIR.glob(pattern))[:-3]:
            old.unlink(missing_ok=True)


def daily_backup():
    today = datetime.now(ZoneInfo(TIMEZONE)).date().isoformat()
    if not (BACKUP_DIR / f"skycode-{today}.db").exists():
        backup_now(today)


def status() -> dict:
    files = sorted(BACKUP_DIR.glob("skycode-*.db")) if BACKUP_DIR.exists() else []
    latest = max(files, key=lambda f: f.stat().st_mtime) if files else None
    return {
        "count": len(files),
        "latest": latest.name if latest else None,
        "latest_at": datetime.fromtimestamp(latest.stat().st_mtime, ZoneInfo(TIMEZONE)).isoformat(timespec="minutes")
        if latest else None,
        "folder": str(BACKUP_DIR),
    }


async def backup_loop():
    while True:
        try:
            await asyncio.to_thread(daily_backup)
        except Exception as e:
            print("backup failed:", e)
        await asyncio.sleep(3600)
