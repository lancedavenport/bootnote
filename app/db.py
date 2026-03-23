"""
Database connection, initialization, and helpers.
"""
import os
import time
import random
import string
import sqlite3
from contextlib import contextmanager

_db_path: str | None = None


def _get_db_path() -> str:
    global _db_path
    if _db_path is not None:
        return _db_path

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default = os.path.join(project_root, "data", "notes.db")
    path = os.environ.get("DB_PATH", "").strip() or default

    # Make relative paths relative to project root
    if not os.path.isabs(path):
        path = os.path.join(project_root, path)

    os.makedirs(os.path.dirname(path), exist_ok=True)
    _db_path = path
    return _db_path


@contextmanager
def get_db():
    conn = sqlite3.connect(_get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                username    TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at  INTEGER NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users (username);

            CREATE TABLE IF NOT EXISTS sessions (
                token       TEXT PRIMARY KEY,
                user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at  INTEGER NOT NULL,
                expires_at  INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions (expires_at);

            CREATE TABLE IF NOT EXISTS notes (
                id              TEXT PRIMARY KEY,
                user_id         INTEGER NOT NULL DEFAULT 0 REFERENCES users(id) ON DELETE CASCADE,
                title           TEXT DEFAULT '',
                ops             TEXT DEFAULT '{"ops": [{"insert": "\\n"}]}',
                plaintext       TEXT DEFAULT '',
                created_at      INTEGER,
                updated_at      INTEGER,
                last_opened_at  INTEGER DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_notes_updated ON notes (updated_at);
            CREATE INDEX IF NOT EXISTS idx_notes_created ON notes (created_at);
            CREATE INDEX IF NOT EXISTS idx_notes_opened  ON notes (last_opened_at);
            CREATE INDEX IF NOT EXISTS idx_notes_user    ON notes (user_id);

            CREATE TABLE IF NOT EXISTS settings (
                key     TEXT NOT NULL,
                user_id INTEGER NOT NULL DEFAULT 0,
                value   TEXT NOT NULL,
                PRIMARY KEY (key, user_id)
            );
        ''')
        _migrate(db)


def _migrate(db):
    """Add columns to legacy tables if missing."""
    note_cols = {r[1] for r in db.execute("PRAGMA table_info(notes)").fetchall()}
    if "user_id" not in note_cols:
        db.execute("ALTER TABLE notes ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0")

    settings_cols = {r[1] for r in db.execute("PRAGMA table_info(settings)").fetchall()}
    if "user_id" not in settings_cols:
        db.execute("ALTER TABLE settings ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0")


def now_ms() -> int:
    return int(time.time() * 1000)


def generate_note_id() -> str:
    chars = string.digits + string.ascii_lowercase
    ts = int(time.time() * 1000)
    encoded = ""
    while ts:
        encoded = chars[ts % 36] + encoded
        ts //= 36
    rand = "".join(random.choices(string.ascii_lowercase + string.digits, k=9))
    return (encoded or "0") + rand