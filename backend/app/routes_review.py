"""Teacher tools: review what the AI flagged, and add words/concepts for Chintu to teach each child."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import core, db, memory, safety

router = APIRouter(prefix="/api")


def _owns(c, class_id: str | None, teacher_id: str) -> None:
    if not class_id or not c.execute("SELECT 1 FROM classes WHERE id=? AND teacher_id=?", (class_id, teacher_id)).fetchone():
        raise HTTPException(404, "class not found for this teacher")


class FlagAction(BaseModel):
    teacher_id: str
    action: str            # ok | wrong | dismiss
    note: str | None = Field(default=None, max_length=200)


@router.post("/flags/{flag_id}")
def resolve_flag(flag_id: int, a: FlagAction):
    """ok = the child was right (or it is an acceptable word); wrong = a real mix-up, Chintu will teach it again."""
    if a.action not in ("ok", "wrong", "dismiss"):
        raise HTTPException(400, "action must be ok, wrong or dismiss")
    with db.connect() as c:
        f = c.execute("SELECT * FROM review_flags WHERE id=?", (flag_id,)).fetchone()
        if not f:
            raise HTTPException(404, "flag not found")
        _owns(c, f["class_id"], a.teacher_id)
        status = {"ok": "ok", "wrong": "wrong", "dismiss": "dismissed"}[a.action]
        c.execute("UPDATE review_flags SET status=?, teacher_note=? WHERE id=?", (status, a.note, flag_id))
        item = core.ITEMS.get(f["item_id"])
        if a.action == "wrong" and item:
            # confirmed mix-up: Chintu will bring this word back for this child, and it shows as "stuck" on the dashboard
            c.execute(
                "INSERT INTO turns (child_id,class_id,item_id,lang,stage,heard,kind,outcome) VALUES (?,?,?,?,?,?,?,?)",
                (f["child_id"], f["class_id"], f["item_id"], None, "chat", f["said"], "unknown", "stumbled"),
            )
        if a.action == "ok" and f["kind"] == "confusion":
            # the teacher says it is a fine word for this picture: recognise it from now on
            c.execute(
                "INSERT INTO new_words (item_id, heard, status, dialect, class_id, child_id) VALUES (?,?, 'approved', 'other', ?, ?)",
                (f["item_id"], f["said"], f["class_id"], f["child_id"]),
            )
    if a.action == "wrong" and item:
        memory.add(f["child_id"], "struggle", item["textbook"], item["id"])
    return {"ok": True, "status": status}


# ---------- teacher-added words / concepts ----------

class CustomIn(BaseModel):
    teacher_id: str
    word: str = Field(min_length=1, max_length=40)
    meaning: str = Field(default="", max_length=60)
    emoji: str = Field(default="", max_length=8)
    kind: str = "homework"                         # homework | concept
    note: str = Field(default="", max_length=300)  # what Chintu should focus on
    child_id: str | None = None                    # None = the whole class


def _row(r, names: dict) -> dict:
    with db.connect() as c:
        done = c.execute("SELECT COUNT(DISTINCT child_id) FROM turns WHERE item_id=? AND outcome='mastered'", (f"c_{r['id']}",)).fetchone()[0]
    return {"id": r["id"], "word": r["word"], "meaning": r["meaning"], "emoji": r["emoji"] or "📘", "kind": r["kind"],
            "note": r["note"], "assigned_to": r["assigned_to"], "assigned_name": names.get(r["assigned_to"], "Whole class"),
            "mastered_by": done, "created_at": r["created_at"]}


@router.get("/class/{class_id}/custom-words")
def list_custom(class_id: str, teacher_id: str):
    with db.connect() as c:
        _owns(c, class_id, teacher_id)
        rows = c.execute("SELECT * FROM custom_items WHERE class_id=? AND active=1 AND homework_id IS NULL ORDER BY id DESC", (class_id,)).fetchall()
        names = {r["id"]: r["name"] for r in c.execute(
            "SELECT ch.id, ch.name FROM enrollments e JOIN children ch ON ch.id=e.child_id WHERE e.class_id=?", (class_id,)).fetchall()}
    return [_row(r, names) for r in rows]


@router.post("/class/{class_id}/custom-words")
def add_custom(class_id: str, b: CustomIn):
    if b.kind not in ("homework", "concept"):
        raise HTTPException(400, "kind must be homework or concept")
    if safety.classify(f"{b.word} {b.note}"):
        raise HTTPException(400, "Please keep words and notes child-friendly.")
    with db.connect() as c:
        _owns(c, class_id, b.teacher_id)
        if b.child_id and not c.execute("SELECT 1 FROM enrollments WHERE child_id=? AND class_id=?", (b.child_id, class_id)).fetchone():
            raise HTTPException(400, "that student is not in this class")
        cur = c.execute(
            "INSERT INTO custom_items (class_id, teacher_id, word, meaning, emoji, kind, note, assigned_to) VALUES (?,?,?,?,?,?,?,?)",
            (class_id, b.teacher_id, b.word.strip(), b.meaning.strip(), b.emoji.strip(), b.kind, b.note.strip(), b.child_id),
        )
        row = c.execute("SELECT * FROM custom_items WHERE id=?", (cur.lastrowid,)).fetchone()
    core.register_custom(row)
    return _row(row, {})


@router.delete("/class/{class_id}/custom-words/{custom_id}")
def delete_custom(class_id: str, custom_id: int, teacher_id: str):
    with db.connect() as c:
        _owns(c, class_id, teacher_id)
        c.execute("UPDATE custom_items SET active=0 WHERE id=? AND class_id=?", (custom_id, class_id))
    core.unregister_custom(custom_id)
    return {"ok": True}
