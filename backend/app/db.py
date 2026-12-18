import sqlite3
from contextlib import contextmanager
from datetime import datetime

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    avatar      TEXT NOT NULL,
    color       TEXT NOT NULL,
    unlock_all  INTEGER NOT NULL DEFAULT 0,
    is_preview  INTEGER NOT NULL DEFAULT 0,
    pin_hash    TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- One row per gradable card a profile has touched.
CREATE TABLE IF NOT EXISTS card_progress (
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    lesson_id   TEXT NOT NULL,
    card_id     TEXT NOT NULL,
    passed      INTEGER NOT NULL DEFAULT 0,
    attempts    INTEGER NOT NULL DEFAULT 0,
    hints_used  INTEGER NOT NULL DEFAULT 0,
    xp          INTEGER NOT NULL DEFAULT 0,
    last_code   TEXT,
    passed_at   TEXT,
    PRIMARY KEY (profile_id, lesson_id, card_id)
);

CREATE TABLE IF NOT EXISTS lessons_done (
    profile_id   INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    lesson_id    TEXT NOT NULL,
    bonus_xp     INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (profile_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS activity (
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    day         TEXT NOT NULL,
    PRIMARY KEY (profile_id, day)
);

CREATE TABLE IF NOT EXISTS badges (
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    badge_id    TEXT NOT NULL,
    earned_at   TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (profile_id, badge_id)
);

CREATE TABLE IF NOT EXISTS files (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    content     TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (profile_id, name)
);

CREATE TABLE IF NOT EXISTS counters (
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    value       INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (profile_id, name)
);

CREATE TABLE IF NOT EXISTS warmup_answers (
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    day         TEXT NOT NULL,
    lesson_id   TEXT NOT NULL,
    card_id     TEXT NOT NULL,
    attempts    INTEGER NOT NULL DEFAULT 0,
    correct     INTEGER NOT NULL DEFAULT 0,
    xp          INTEGER NOT NULL DEFAULT 0,
    answered_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (profile_id, day, lesson_id, card_id)
);

CREATE TABLE IF NOT EXISTS settings (
    name        TEXT PRIMARY KEY,
    value       TEXT NOT NULL
);

-- profile_id is NULL for the admin.
CREATE TABLE IF NOT EXISTS sessions (
    token_hash  TEXT PRIMARY KEY,
    profile_id  INTEGER REFERENCES profiles(id) ON DELETE CASCADE,
    expires_at  TEXT NOT NULL
);

-- base_hash identifies the original lesson an edit was made from.
CREATE TABLE IF NOT EXISTS lesson_edits (
    lesson_id   TEXT PRIMARY KEY,
    source      TEXT NOT NULL,
    base_hash   TEXT NOT NULL,
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS migrations (
    name        TEXT PRIMARY KEY,
    applied_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

# Schema changes for existing databases, applied in order and recorded so each runs once.
MIGRATIONS: list[tuple[str, list[str]]] = []


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    existed = DB_PATH.exists()
    with connect() as conn:
        conn.executescript(SCHEMA)
        done = {r["name"] for r in conn.execute("SELECT name FROM migrations")}
    pending = [m for m in MIGRATIONS if m[0] not in done]
    if pending and existed:
        from .backup import backup_now

        backup_now("premigration-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    with connect() as conn:
        for name, statements in pending:
            # A new database already has the latest schema.
            for sql in statements if existed else []:
                conn.execute(sql)
            conn.execute("INSERT INTO migrations(name) VALUES (?)", (name,))


def get_setting(conn, name: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM settings WHERE name=?", (name,)).fetchone()
    return row["value"] if row else default


def set_setting(conn, name: str, value: str):
    conn.execute("INSERT INTO settings(name, value) VALUES (?,?) "
                 "ON CONFLICT(name) DO UPDATE SET value=excluded.value", (name, value))


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
