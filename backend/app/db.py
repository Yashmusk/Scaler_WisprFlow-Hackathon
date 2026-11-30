import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from . import backup, config

SCHEMA = """
CREATE TABLE IF NOT EXISTS teachers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS classes (
    id TEXT PRIMARY KEY,
    teacher_id TEXT NOT NULL,
    name TEXT NOT NULL,
    subject TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'hi',   -- language taught in this class, chosen by the teacher
    code TEXT NOT NULL UNIQUE,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS children (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    avatar TEXT NOT NULL DEFAULT '🦁',
    guardian_token TEXT,
    class_language TEXT,
    script_pref TEXT DEFAULT 'native',   -- how Chintu writes to this child: native | roman (Hinglish)
    consent_at TEXT,                    -- when a parent/teacher agreed to the child using Bolona
    script_hist TEXT DEFAULT '',        -- the last 6 typed messages: r = Roman, n = native script
    language TEXT NOT NULL DEFAULT 'hi',
    sessions INTEGER NOT NULL DEFAULT 0,
    last_seen TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS enrollments (
    child_id TEXT NOT NULL,
    class_id TEXT NOT NULL,
    PRIMARY KEY (child_id, class_id)
);
CREATE TABLE IF NOT EXISTS elders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    name TEXT NOT NULL,
    relation TEXT NOT NULL,
    phone TEXT,
    language TEXT NOT NULL DEFAULT 'hi'
);
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    class_id TEXT,
    item_id TEXT NOT NULL,
    lang TEXT,
    stage TEXT NOT NULL,          -- ask | explain | practice | home_word
    heard TEXT NOT NULL,
    kind TEXT NOT NULL,           -- textbook | dialect | unknown
    word TEXT,
    dialect TEXT,
    outcome TEXT,                 -- last turn of a round: mastered | knew_textbook | stumbled
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS new_words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id TEXT NOT NULL,
    heard TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending | approved | rejected
    dialect TEXT,
    lang TEXT,
    class_id TEXT,
    child_id TEXT,
    source TEXT NOT NULL DEFAULT 'child',    -- child | elder
    who TEXT,                                -- elder's name when source = elder
    token TEXT,                              -- public id for the family "is this right?" link
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
-- Family / teacher answers to "is the child saying this correctly in your boli?"
CREATE TABLE IF NOT EXISTS word_votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id INTEGER NOT NULL,
    voter TEXT NOT NULL,
    verdict TEXT NOT NULL,        -- correct | incorrect
    suggestion TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
-- Chintu's memory of each child: facts, learned words, struggles, rolling summary.
CREATE TABLE IF NOT EXISTS memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    kind TEXT NOT NULL,           -- learned | home_word | struggle | said | fact | elder_word | summary
    text TEXT NOT NULL,
    item_id TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    role TEXT NOT NULL,           -- child | chintu
    text TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS game_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    class_id TEXT,
    game TEXT NOT NULL,
    item_id TEXT,
    correct INTEGER NOT NULL,
    points INTEGER NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS safety_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    class_id TEXT,
    category TEXT NOT NULL,       -- self_harm | abuse_risk | inappropriate
    quote TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',   -- new | seen | logged
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS parent_settings (
    child_id TEXT PRIMARY KEY,
    chat_enabled INTEGER NOT NULL DEFAULT 1,
    daily_limit INTEGER NOT NULL DEFAULT 40
);
-- Things the AI thinks may be wrong, for the teacher to review (e.g. a child calls an umbrella a cat).
CREATE TABLE IF NOT EXISTS review_flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id TEXT NOT NULL,
    class_id TEXT,
    item_id TEXT NOT NULL,
    kind TEXT NOT NULL,           -- confusion | ai_concern
    said TEXT NOT NULL,
    note TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',   -- open | ok | wrong | dismissed
    teacher_note TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
-- Words / concepts a teacher adds for Chintu to teach (homework or a concept), to everyone or one child.
CREATE TABLE IF NOT EXISTS custom_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id TEXT NOT NULL,
    teacher_id TEXT NOT NULL,
    word TEXT NOT NULL,
    meaning TEXT,
    emoji TEXT,
    kind TEXT NOT NULL DEFAULT 'homework',   -- homework | concept
    note TEXT,
    assigned_to TEXT,                         -- child id, NULL = whole class
    homework_id INTEGER,                      -- set when the word belongs to a homework assignment
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
-- Homework: games to play + keywords/concept; the child submits, the teacher reviews with stars and a note.
CREATE TABLE IF NOT EXISTS homework (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id TEXT NOT NULL,
    teacher_id TEXT NOT NULL,
    title TEXT NOT NULL,
    note TEXT,
    games TEXT NOT NULL DEFAULT '[]',     -- JSON list of game ids
    due TEXT,
    assigned_to TEXT,                     -- child id, NULL = whole class
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS homework_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    homework_id INTEGER NOT NULL,
    child_id TEXT NOT NULL,
    snapshot TEXT NOT NULL,               -- JSON: what the child did
    stars INTEGER,
    teacher_note TEXT,
    reviewed_at TEXT,
    seen INTEGER NOT NULL DEFAULT 0,
    submitted_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (homework_id, child_id)
);
CREATE INDEX IF NOT EXISTS idx_games_child ON game_results (child_id);
CREATE INDEX IF NOT EXISTS idx_turns_class ON turns (class_id, child_id);
CREATE INDEX IF NOT EXISTS idx_memory_child ON memory (child_id, kind);
"""

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_id() -> str:
    return uuid.uuid4().hex[:12]


@contextmanager
def connect():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
        if conn.total_changes:
            backup.touch()
    finally:
        conn.close()


def homework_for_item(item_id: str) -> dict | None:
    """The homework a teacher's custom word/concept belongs to (title + game ids), or None."""
    import json
    if not item_id.startswith("c_") or not item_id[2:].isdigit():
        return None
    with connect() as c:
        row = c.execute("SELECT h.id, h.title, h.games FROM custom_items i JOIN homework h ON h.id=i.homework_id WHERE i.id=? AND h.active=1", (int(item_id[2:]),)).fetchone()
    return {"id": row["id"], "title": row["title"], "games": json.loads(row["games"])} if row else None


def init() -> None:
    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with connect() as c:
        c.executescript(SCHEMA)
        cols = {r[1] for r in c.execute("PRAGMA table_info(new_words)")}
        if "token" not in cols:   # database created by an older build
            c.execute("ALTER TABLE new_words ADD COLUMN token TEXT")
        kid_cols = {r[1] for r in c.execute("PRAGMA table_info(children)")}
        if "guardian_token" not in kid_cols:
            c.execute("ALTER TABLE children ADD COLUMN guardian_token TEXT")
        if "class_language" not in kid_cols:
            c.execute("ALTER TABLE children ADD COLUMN class_language TEXT")
        for col, ddl in (("script_pref", "TEXT DEFAULT 'native'"), ("script_hist", "TEXT DEFAULT ''"), ("consent_at", "TEXT")):
            if col not in kid_cols:
                c.execute(f"ALTER TABLE children ADD COLUMN {col} {ddl}")
        item_cols = {r[1] for r in c.execute("PRAGMA table_info(custom_items)")}
        if "homework_id" not in item_cols:
            c.execute("ALTER TABLE custom_items ADD COLUMN homework_id INTEGER")
        class_cols = {r[1] for r in c.execute("PRAGMA table_info(classes)")}
        if "language" not in class_cols:   # set by the teacher: the language taught in this class
            c.execute("ALTER TABLE classes ADD COLUMN language TEXT NOT NULL DEFAULT 'hi'")
        import secrets
        for r in c.execute("SELECT id FROM children WHERE guardian_token IS NULL").fetchall():
            c.execute("UPDATE children SET guardian_token=? WHERE id=?", (secrets.token_urlsafe(12), r["id"]))


def add_new_word(c, item_id, heard, lang, class_id, child_id, source="child", who=None) -> int:
    """A word the app could not match: queued for the teacher AND given a link families can check."""
    import secrets

    cur = c.execute(
        "INSERT INTO new_words (item_id, heard, lang, class_id, child_id, source, who, token) VALUES (?,?,?,?,?,?,?,?)",
        (item_id, heard, lang, class_id, child_id, source, who, secrets.token_urlsafe(8)),
    )
    return cur.lastrowid


def class_code(c: sqlite3.Connection) -> str:
    import secrets

    while True:
        code = "BOL-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(4))
        if not c.execute("SELECT 1 FROM classes WHERE code=?", (code,)).fetchone():
            return code


def approved_variants(item_id: str, lang: str | None = None) -> dict[str, list[str]]:
    """Teacher-approved home words for a picture: {dialect: [words]}."""
    with connect() as c:
        rows = c.execute(
            "SELECT dialect, heard FROM new_words WHERE item_id=? AND status='approved' AND (lang IS NULL OR lang=?)",
            (item_id, lang),
        ).fetchall()
    out: dict[str, list[str]] = {}
    for r in rows:
        out.setdefault(r["dialect"] or "other", []).append(r["heard"])
    return out


LEVELS = ["Cub", "Explorer", "Word Wizard", "Boli Star", "Bolona Champion"]


def points(child_id: str) -> dict:
    """Total points = game points + 15 per word mastered by talking to Chintu. Level = every 100 points."""
    with connect() as c:
        games = c.execute("SELECT COALESCE(SUM(points),0) FROM game_results WHERE child_id=?", (child_id,)).fetchone()[0]
        mastered = c.execute(
            "SELECT COUNT(DISTINCT item_id) FROM turns WHERE child_id=? AND outcome='mastered'", (child_id,)
        ).fetchone()[0]
    total = games + 15 * mastered
    level = total // 100
    return {
        "total": total, "level": level + 1, "title": LEVELS[min(level, len(LEVELS) - 1)],
        "into_level": total % 100, "next_at": 100,
    }


def parent_settings(child_id: str) -> dict:
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO parent_settings (child_id) VALUES (?)", (child_id,))
        r = c.execute("SELECT chat_enabled, daily_limit FROM parent_settings WHERE child_id=?", (child_id,)).fetchone()
    return {"chat_enabled": bool(r["chat_enabled"]), "daily_limit": r["daily_limit"]}


def child_turns_today(child_id: str) -> int:
    with connect() as c:
        return c.execute(
            "SELECT COUNT(*) FROM messages WHERE child_id=? AND role='child' AND date(created_at)=date('now')", (child_id,)
        ).fetchone()[0]


def add_flag(child_id: str, class_id: str | None, item_id: str, kind: str, said: str, note: str) -> None:
    """Queue something for the teacher to review (once: the same open flag is not repeated)."""
    with connect() as c:
        dup = c.execute(
            "SELECT 1 FROM review_flags WHERE child_id=? AND item_id=? AND kind=? AND said=? AND status='open'",
            (child_id, item_id, kind, said),
        ).fetchone()
        if not dup:
            c.execute(
                "INSERT INTO review_flags (child_id, class_id, item_id, kind, said, note) VALUES (?,?,?,?,?,?)",
                (child_id, class_id, item_id, kind, said[:80], note[:240]),
            )
