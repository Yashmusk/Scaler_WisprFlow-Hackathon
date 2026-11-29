import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    stage TEXT NOT NULL,          -- ask | explain | practice | home_word
    heard TEXT NOT NULL,
    kind TEXT NOT NULL,           -- textbook | dialect | unknown
    word TEXT,
    dialect TEXT,
    outcome TEXT,                 -- set on the last turn of a round: mastered | knew_textbook | stumbled
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS new_words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL,
    heard TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending | approved | rejected
    dialect TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def connect():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init() -> None:
    with connect() as c:
        c.executescript(SCHEMA)


def approved_variants(item_id: str) -> dict[str, list[str]]:
    with connect() as c:
        rows = c.execute(
            "SELECT dialect, heard FROM new_words WHERE item_id=? AND status='approved'", (item_id,)
        ).fetchall()
    out: dict[str, list[str]] = {}
    for r in rows:
        out.setdefault(r["dialect"] or "other", []).append(r["heard"])
    return out
