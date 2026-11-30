"""Homework: a teacher assigns games to play + keywords/concepts for Chintu to teach; the child submits when the tasks
are done; the teacher reviews it and sends back stars and a note, which pops up for the child."""
import json
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import core, db, safety
from .routes_games import GAMES
from .routes_kid import get_child
from .routes_review import _owns

router = APIRouter(prefix="/api")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------- progress ----------

def _tasks(c, hw, child_id: str) -> dict:
    """What this child has done on this homework since it was assigned."""
    games = json.loads(hw["games"])
    gdone = {
        g: bool(c.execute("SELECT 1 FROM game_results WHERE child_id=? AND game=? AND created_at>=?", (child_id, g, hw["created_at"])).fetchone())
        for g in games
    }
    words = []
    for w in c.execute("SELECT id, word, emoji FROM custom_items WHERE homework_id=? AND active=1", (hw["id"],)).fetchall():
        iid = f"c_{w['id']}"
        turns = c.execute("SELECT COUNT(*) FROM turns WHERE child_id=? AND item_id=? AND created_at>=?", (child_id, iid, hw["created_at"])).fetchone()[0]
        mastered = bool(c.execute("SELECT 1 FROM turns WHERE child_id=? AND item_id=? AND outcome='mastered'", (child_id, iid)).fetchone())
        words.append({"item_id": iid, "word": w["word"], "emoji": w["emoji"] or "📘", "turns": turns, "done": turns > 0, "mastered": mastered})
    ready = all(gdone.values()) and all(w["done"] for w in words)
    return {"games": [{"id": g, "done": d} for g, d in gdone.items()], "words": words, "ready": ready}


def _snapshot(c, hw, child_id: str) -> dict:
    games = {}
    for g in json.loads(hw["games"]):
        r = c.execute("SELECT COUNT(*) AS n, COALESCE(SUM(correct),0) AS k FROM game_results WHERE child_id=? AND game=? AND created_at>=?",
                      (child_id, g, hw["created_at"])).fetchone()
        games[g] = {"answers": r["n"], "correct": r["k"]}
    t = _tasks(c, hw, child_id)
    return {"games": games, "words": [{"word": w["word"], "emoji": w["emoji"], "turns": w["turns"], "mastered": w["mastered"]} for w in t["words"]]}


def _status(task: dict, sub) -> str:
    if sub:
        return "submitted"
    if task["ready"]:
        return "ready"
    started = any(g["done"] for g in task["games"]) or any(w["done"] for w in task["words"])
    return "in_progress" if started else "not_started"


# ---------- teacher ----------

class HomeworkIn(BaseModel):
    teacher_id: str
    title: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=400)        # the concept / instructions
    games: list[str] = Field(default_factory=list, max_length=8)
    keywords: list[str] = Field(default_factory=list, max_length=10)
    kind: str = "keywords"                               # keywords = picture cards | concept = Chintu explains the idea
    due: str | None = None
    child_id: str | None = None                          # None = the whole class


@router.post("/class/{class_id}/homework")
def create_homework(class_id: str, b: HomeworkIn):
    if b.kind not in ("keywords", "concept"):
        raise HTTPException(400, "kind must be keywords or concept")
    words = [w.strip() for w in b.keywords if w.strip()] if b.kind == "keywords" else []
    if any(len(w) > 40 for w in words):
        raise HTTPException(400, "each keyword must be at most 40 characters")
    if any(g not in GAMES for g in b.games):
        raise HTTPException(400, "unknown game")
    if b.due and not DATE.match(b.due):
        raise HTTPException(400, "due date must look like 2026-12-05")
    if b.kind == "keywords" and not b.games and not words and not b.note.strip():
        raise HTTPException(400, "Add a game, a keyword or a note for the homework.")
    if safety.classify(" ".join([b.title, b.note, *words])):
        raise HTTPException(400, "Please keep homework child-friendly.")
    with db.connect() as c:
        _owns(c, class_id, b.teacher_id)
        if b.child_id and not c.execute("SELECT 1 FROM enrollments WHERE child_id=? AND class_id=?", (b.child_id, class_id)).fetchone():
            raise HTTPException(400, "that student is not in this class")
        hid = c.execute(
            "INSERT INTO homework (class_id, teacher_id, title, note, games, due, assigned_to) VALUES (?,?,?,?,?,?,?)",
            (class_id, b.teacher_id, b.title.strip(), b.note.strip(), json.dumps(list(dict.fromkeys(b.games))), b.due, b.child_id),
        ).lastrowid
        if b.kind == "concept":
            cur = c.execute(
                "INSERT INTO custom_items (class_id, teacher_id, word, meaning, emoji, kind, note, assigned_to, homework_id) VALUES (?,?,?,?,?,?,?,?,?)",
                (class_id, b.teacher_id, b.title.strip(), b.title.strip(), "💡", "concept", b.note.strip(), b.child_id, hid),
            )
            core.register_custom(c.execute("SELECT * FROM custom_items WHERE id=?", (cur.lastrowid,)).fetchone())
        for w in dict.fromkeys(words):
            cur = c.execute(
                "INSERT INTO custom_items (class_id, teacher_id, word, meaning, emoji, kind, note, assigned_to, homework_id) VALUES (?,?,?,?,?,?,?,?,?)",
                (class_id, b.teacher_id, w, "", "", "homework", b.note.strip(), b.child_id, hid),
            )
            core.register_custom(c.execute("SELECT * FROM custom_items WHERE id=?", (cur.lastrowid,)).fetchone())
    return {"id": hid}


@router.get("/class/{class_id}/homework")
def list_homework(class_id: str, teacher_id: str):
    out = []
    with db.connect() as c:
        _owns(c, class_id, teacher_id)
        kids = c.execute("SELECT ch.id, ch.name, ch.avatar FROM enrollments e JOIN children ch ON ch.id=e.child_id WHERE e.class_id=?", (class_id,)).fetchall()
        names = {k["id"]: k for k in kids}
        for hw in c.execute("SELECT * FROM homework WHERE class_id=? AND active=1 ORDER BY id DESC", (class_id,)).fetchall():
            targets = [names[hw["assigned_to"]]] if hw["assigned_to"] in names else ([] if hw["assigned_to"] else list(kids))
            subs = {s["child_id"]: s for s in c.execute("SELECT * FROM homework_submissions WHERE homework_id=?", (hw["id"],)).fetchall()}
            students = []
            for k in targets:
                s = subs.get(k["id"])
                students.append({
                    "id": k["id"], "name": k["name"], "avatar": k["avatar"], "status": _status(_tasks(c, hw, k["id"]), s),
                    "submission": None if not s else {
                        "id": s["id"], "submitted_at": s["submitted_at"], "snapshot": json.loads(s["snapshot"]),
                        "stars": s["stars"], "teacher_note": s["teacher_note"], "reviewed": s["reviewed_at"] is not None,
                    },
                })
            words = [w["word"] for w in c.execute("SELECT word FROM custom_items WHERE homework_id=? AND active=1", (hw["id"],)).fetchall()]
            out.append({
                "id": hw["id"], "title": hw["title"], "note": hw["note"], "games": json.loads(hw["games"]), "keywords": words,
                "due": hw["due"], "assigned_name": names[hw["assigned_to"]]["name"] if hw["assigned_to"] in names else "Whole class",
                "students": students, "submitted": sum(1 for s in students if s["submission"]),
                "to_review": sum(1 for s in students if s["submission"] and not s["submission"]["reviewed"]),
            })
    return out


@router.delete("/class/{class_id}/homework/{hw_id}")
def delete_homework(class_id: str, hw_id: int, teacher_id: str):
    with db.connect() as c:
        _owns(c, class_id, teacher_id)
        ids = [r["id"] for r in c.execute("SELECT id FROM custom_items WHERE homework_id=?", (hw_id,)).fetchall()]
        c.execute("UPDATE homework SET active=0 WHERE id=? AND class_id=?", (hw_id, class_id))
        c.execute("UPDATE custom_items SET active=0 WHERE homework_id=?", (hw_id,))
    for i in ids:
        core.unregister_custom(i)
    return {"ok": True}


class ReviewIn(BaseModel):
    teacher_id: str
    stars: int = Field(ge=1, le=5)
    note: str = Field(default="", max_length=300)


@router.post("/homework/submissions/{sub_id}/review")
def review(sub_id: int, r: ReviewIn):
    if safety.classify(r.note):
        raise HTTPException(400, "Please keep notes child-friendly.")
    with db.connect() as c:
        s = c.execute("SELECT s.*, h.class_id FROM homework_submissions s JOIN homework h ON h.id=s.homework_id WHERE s.id=?", (sub_id,)).fetchone()
        if not s:
            raise HTTPException(404, "submission not found")
        _owns(c, s["class_id"], r.teacher_id)
        c.execute("UPDATE homework_submissions SET stars=?, teacher_note=?, reviewed_at=datetime('now'), seen=0 WHERE id=?",
                  (r.stars, r.note.strip(), sub_id))
    return {"ok": True}


# ---------- child ----------

@router.get("/kid/{child_id}/homework")
def my_homework(child_id: str):
    get_child(child_id)
    out = []
    with db.connect() as c:
        rows = c.execute(
            "SELECT h.*, t.name AS teacher FROM homework h JOIN enrollments e ON e.class_id=h.class_id AND e.child_id=? "
            "JOIN teachers t ON t.id=h.teacher_id WHERE h.active=1 AND (h.assigned_to IS NULL OR h.assigned_to=?) ORDER BY h.id DESC",
            (child_id, child_id),
        ).fetchall()
        for hw in rows:
            task = _tasks(c, hw, child_id)
            s = c.execute("SELECT * FROM homework_submissions WHERE homework_id=? AND child_id=?", (hw["id"], child_id)).fetchone()
            out.append({
                "id": hw["id"], "title": hw["title"], "note": hw["note"], "due": hw["due"], "teacher": hw["teacher"], "class_id": hw["class_id"],
                **task, "status": _status(task, s),
                "submission": None if not s else {"stars": s["stars"], "teacher_note": s["teacher_note"], "reviewed": s["reviewed_at"] is not None},
            })
    return out


class SubmitIn(BaseModel):
    child_id: str


@router.post("/homework/{hw_id}/submit")
def submit(hw_id: int, b: SubmitIn):
    get_child(b.child_id)
    with db.connect() as c:
        hw = c.execute(
            "SELECT h.* FROM homework h JOIN enrollments e ON e.class_id=h.class_id AND e.child_id=? "
            "WHERE h.id=? AND h.active=1 AND (h.assigned_to IS NULL OR h.assigned_to=?)", (b.child_id, hw_id, b.child_id),
        ).fetchone()
        if not hw:
            raise HTTPException(404, "homework not found")
        if c.execute("SELECT 1 FROM homework_submissions WHERE homework_id=? AND child_id=?", (hw_id, b.child_id)).fetchone():
            return {"ok": True, "already": True}
        if not _tasks(c, hw, b.child_id)["ready"]:
            raise HTTPException(400, "Finish all the tasks first, then submit.")
        c.execute("INSERT INTO homework_submissions (homework_id, child_id, snapshot) VALUES (?,?,?)",
                  (hw_id, b.child_id, json.dumps(_snapshot(c, hw, b.child_id))))
    return {"ok": True, "already": False}


@router.get("/kid/{child_id}/feedback")
def feedback(child_id: str):
    """Teacher reviews the child has not seen yet: shown as a popup."""
    get_child(child_id)
    with db.connect() as c:
        rows = c.execute(
            "SELECT s.id, s.stars, s.teacher_note, h.title, t.name AS teacher FROM homework_submissions s "
            "JOIN homework h ON h.id=s.homework_id JOIN teachers t ON t.id=h.teacher_id "
            "WHERE s.child_id=? AND s.reviewed_at IS NOT NULL AND s.seen=0 ORDER BY s.id", (child_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("/kid/{child_id}/feedback/{sub_id}/seen")
def feedback_seen(child_id: str, sub_id: int):
    with db.connect() as c:
        c.execute("UPDATE homework_submissions SET seen=1 WHERE id=? AND child_id=?", (sub_id, child_id))
    return {"ok": True}
