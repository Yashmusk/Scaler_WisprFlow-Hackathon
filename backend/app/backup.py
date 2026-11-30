"""Keeps the SQLite database alive across redeploys on hosts with a throw-away disk (Render free).

Optional and free: set SUPABASE_URL, SUPABASE_SERVICE_KEY (and optionally SUPABASE_BUCKET, default "bolona") and the
database file is restored from Supabase Storage on start, and saved there a few seconds after every change and when the
server shuts down. Without those variables nothing happens (local Docker keeps its data in a volume instead).
Single server only: this is a snapshot, not a shared database."""
import logging
import os
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

import httpx

from . import config

log = logging.getLogger("bolona.backup")
_dirty = threading.Event()
_lock = threading.Lock()
DELAY = 5.0   # seconds to wait after a change, so a burst of writes is one upload


def enabled() -> bool:
    return bool(config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY)


def _url() -> str:
    return f"{config.SUPABASE_URL.rstrip('/')}/storage/v1/object/{config.SUPABASE_BUCKET}/bolona.db"


def _headers() -> dict:
    key = config.SUPABASE_SERVICE_KEY
    if key.startswith("sb_"):   # new-style sb_secret_ keys are not JWTs: they go in the apikey header only
        return {"apikey": key}
    return {"Authorization": f"Bearer {key}", "apikey": key}   # legacy service_role JWT


def restore() -> bool:
    """Download the saved database if this server has none yet. Never raises."""
    if not enabled() or Path(config.DB_PATH).exists():
        return False
    try:
        r = httpx.get(_url(), headers=_headers(), timeout=30)
        if r.status_code == 200 and r.content[:15] == b"SQLite format 3":
            Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
            Path(config.DB_PATH).write_bytes(r.content)
            log.warning("database restored from Supabase (%d bytes)", len(r.content))
            return True
        log.warning("no saved database found (%s)", r.status_code)
    except Exception as e:  # noqa: BLE001
        log.warning("restore failed: %s", e)
    return False


def save() -> bool:
    """Upload a consistent snapshot. Never raises."""
    if not enabled() or not Path(config.DB_PATH).exists():
        return False
    with _lock:
        tmp = Path(tempfile.gettempdir()) / "bolona_snapshot.db"
        try:
            src = sqlite3.connect(config.DB_PATH)
            dst = sqlite3.connect(tmp)
            src.backup(dst)
            src.close(); dst.close()
            r = httpx.post(_url(), headers={**_headers(), "x-upsert": "true", "Content-Type": "application/octet-stream"},
                           content=tmp.read_bytes(), timeout=60)
            if r.status_code >= 400:
                log.warning("save failed: %s %s", r.status_code, r.text[:120])
                return False
            return True
        except Exception as e:  # noqa: BLE001
            log.warning("save failed: %s", e)
            return False


def touch() -> None:
    if enabled():
        _dirty.set()


def _worker() -> None:
    while True:
        _dirty.wait()
        time.sleep(DELAY)
        _dirty.clear()
        if not save():
            _dirty.set()
            time.sleep(30)


def start() -> None:
    if enabled():
        threading.Thread(target=_worker, daemon=True, name="db-backup").start()
