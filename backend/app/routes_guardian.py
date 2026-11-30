"""Parent / guardian page: safety alerts, daily limits, pause, and what Chintu remembers. Opened from a private link."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import db, memory

router = APIRouter(prefix="/api/guardian")


def _child(token: str) -> dict:
    with db.connect() as c:
        row = c.execute("SELECT * FROM children WHERE guardian_token=?", (token,)).fetchone()
    if not row:
        raise HTTPException(404, "This parent link is not valid.")
    return dict(row)


@router.get("/{token}")
def overview(token: str):
    child = _child(token)
    cid = child["id"]
    ctx = memory.context(cid)
    with db.connect() as c:
        alerts = c.execute(
            "SELECT id, category, quote, status, created_at FROM safety_alerts WHERE child_id=? ORDER BY id DESC LIMIT 30", (cid,)
        ).fetchall()
        family = c.execute("SELECT name, relation FROM elders WHERE child_id=?", (cid,)).fetchall()
    return {
        "child": {"name": child["name"], "avatar": child["avatar"], "language": child["language"], "sessions": child["sessions"],
                  "consent_at": child["consent_at"]},
        "settings": db.parent_settings(cid),
        "usage_today": db.child_turns_today(cid),
        "alerts": [dict(a) for a in alerts],
        "family": [dict(f) for f in family],
        "summary": ctx.get("summary", ""), "learned": ctx.get("learned", []), "home_words": ctx.get("home_words", []),
        "struggles": ctx.get("struggles", []), "topics": ctx.get("topics", []),
    }


class SettingsIn(BaseModel):
    chat_enabled: bool = True
    daily_limit: int = Field(default=40, ge=0, le=500)   # chat turns per day, 0 = no limit


@router.put("/{token}/settings")
def save_settings(token: str, s: SettingsIn):
    cid = _child(token)["id"]
    db.parent_settings(cid)
    with db.connect() as c:
        c.execute("UPDATE parent_settings SET chat_enabled=?, daily_limit=? WHERE child_id=?", (int(s.chat_enabled), s.daily_limit, cid))
    return db.parent_settings(cid)


@router.post("/{token}/alerts/{alert_id}/seen")
def mark_seen(token: str, alert_id: int):
    cid = _child(token)["id"]
    with db.connect() as c:
        c.execute("UPDATE safety_alerts SET status='seen' WHERE id=? AND child_id=? AND status='new'", (alert_id, cid))
    return {"ok": True}


@router.delete("/{token}/memory")
def forget(token: str):
    cid = _child(token)["id"]
    with db.connect() as c:
        c.execute("DELETE FROM memory WHERE child_id=?", (cid,))
        c.execute("DELETE FROM messages WHERE child_id=?", (cid,))
    return {"ok": True}
