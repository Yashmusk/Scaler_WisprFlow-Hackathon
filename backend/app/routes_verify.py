"""Family check: when Chintu hears a word he can't match, parents/elders are asked "is the child saying this
correctly in your boli?". Delivery is a share link (WhatsApp/SMS via the phone's own share sheet, free);
the answers show up next to the word on the teacher's dashboard.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import core, db
from .routes_kid import get_child

router = APIRouter(prefix="/api")


def _word(c, token: str):
    row = c.execute("SELECT * FROM new_words WHERE token=?", (token,)).fetchone()
    if not row:
        raise HTTPException(404, "This link is not valid any more.")
    return row


def _votes(c, word_id: int) -> list[dict]:
    rows = c.execute("SELECT voter, verdict, suggestion FROM word_votes WHERE word_id=? ORDER BY id", (word_id,)).fetchall()
    return [dict(r) for r in rows]


@router.get("/verify/{token}")
def get_check(token: str):
    with db.connect() as c:
        w = _word(c, token)
        child = c.execute("SELECT name FROM children WHERE id=?", (w["child_id"],)).fetchone()
        item = core.ITEMS.get(w["item_id"])
        return {
            "heard": w["heard"], "status": w["status"], "child": child["name"] if child else "Your child",
            "emoji": item["emoji"] if item else "", "textbook": item["textbook"] if item else "",
            "meaning": item["meaning"] if item else "", "votes": _votes(c, w["id"]),
        }


class VoteIn(BaseModel):
    voter: str = Field(default="Family", max_length=40)
    verdict: str
    suggestion: str | None = Field(default=None, max_length=40)


@router.post("/verify/{token}")
def vote(token: str, v: VoteIn):
    if v.verdict not in ("correct", "incorrect"):
        raise HTTPException(400, "verdict must be correct or incorrect")
    with db.connect() as c:
        w = _word(c, token)
        c.execute(
            "INSERT INTO word_votes (word_id, voter, verdict, suggestion) VALUES (?,?,?,?)",
            (w["id"], v.voter.strip() or "Family", v.verdict, (v.suggestion or "").strip() or None),
        )
    return {"ok": True}


@router.get("/kid/{child_id}/checks")
def my_checks(child_id: str):
    """Words Chintu could not match for this child, with the link to send to family and what they answered."""
    get_child(child_id)
    with db.connect() as c:
        rows = c.execute(
            "SELECT * FROM new_words WHERE child_id=? AND token IS NOT NULL ORDER BY id DESC LIMIT 20", (child_id,)
        ).fetchall()
        out = []
        for w in rows:
            item = core.ITEMS.get(w["item_id"])
            out.append({
                "token": w["token"], "heard": w["heard"], "status": w["status"],
                "emoji": item["emoji"] if item else "", "textbook": item["textbook"] if item else "",
                "votes": _votes(c, w["id"]),
            })
    return out
