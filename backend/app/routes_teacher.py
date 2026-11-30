"""Teacher side: login (dev stage: no real credentials), classes with join codes, per-class dashboard."""
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import core, db, languages

router = APIRouter(prefix="/api")


class LoginIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    email: str = Field(default="", max_length=120)
    password: str = Field(default="", max_length=120)   # dev stage: accepted but not checked


@router.post("/teacher/login")
def login(b: LoginIn):
    """Dev-stage sign-in: finds or creates the teacher by email (or name). Real auth comes later."""
    email = (b.email.strip().lower() or f"{b.name.strip().lower().replace(' ', '.')}@dev.local")
    with db.connect() as c:
        row = c.execute("SELECT * FROM teachers WHERE email=?", (email,)).fetchone()
        if not row:
            tid = db.new_id()
            c.execute("INSERT INTO teachers (id, name, email) VALUES (?,?,?)", (tid, b.name.strip(), email))
            return {"teacher_id": tid, "name": b.name.strip()}
    return {"teacher_id": row["id"], "name": row["name"]}


def _owned_class(c, class_id: str, teacher_id: str):
    row = c.execute("SELECT * FROM classes WHERE id=? AND teacher_id=?", (class_id, teacher_id)).fetchone()
    if not row:
        raise HTTPException(404, "class not found for this teacher")
    return row


@router.get("/teacher/{teacher_id}/classes")
def my_classes(teacher_id: str):
    with db.connect() as c:
        rows = c.execute(
            "SELECT cl.*, (SELECT COUNT(*) FROM enrollments e WHERE e.class_id=cl.id) AS students "
            "FROM classes cl WHERE teacher_id=? ORDER BY created_at DESC",
            (teacher_id,),
        ).fetchall()
    return [dict(r) for r in rows]


class ClassIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    subject: str = "evs"
    language: str = "hi"   # language taught in class. Chintu teaches its words while chatting in each child's home boli


@router.post("/teacher/{teacher_id}/classes")
def create_class(teacher_id: str, b: ClassIn):
    if b.subject not in {s["id"] for s in core.SUBJECTS}:
        raise HTTPException(400, "unknown subject")
    with db.connect() as c:
        if not c.execute("SELECT 1 FROM teachers WHERE id=?", (teacher_id,)).fetchone():
            raise HTTPException(404, "teacher not found, please sign in again")
        cid = db.new_id()
        code = db.class_code(c)
        c.execute(
            "INSERT INTO classes (id, teacher_id, name, subject, code, language) VALUES (?,?,?,?,?,?)",
            (cid, teacher_id, b.name.strip(), b.subject, code, languages.pair(None, b.language)[1].code),
        )
    return {"id": cid, "name": b.name.strip(), "subject": b.subject, "code": code, "students": 0,
            "language": languages.pair(None, b.language)[1].code}


@router.get("/class/{class_id}/dashboard")
def dashboard(class_id: str, teacher_id: str):
    with db.connect() as c:
        cl = _owned_class(c, class_id, teacher_id)
        kids = c.execute(
            "SELECT ch.* FROM enrollments e JOIN children ch ON ch.id=e.child_id WHERE e.class_id=?", (class_id,)
        ).fetchall()
        turns = c.execute("SELECT * FROM turns WHERE class_id=? ORDER BY id", (class_id,)).fetchall()
        kid_ids = [k["id"] for k in kids]
        games = c.execute(
            f"SELECT * FROM game_results WHERE child_id IN ({','.join('?' * len(kid_ids)) or 'NULL'})", kid_ids
        ).fetchall()
        pending = c.execute(
            "SELECT * FROM new_words WHERE status='pending' AND (class_id=? OR class_id IS NULL) ORDER BY id DESC", (class_id,)
        ).fetchall()
        alerts = c.execute(
            f"SELECT a.*, ch.name FROM safety_alerts a JOIN children ch ON ch.id=a.child_id "
            f"WHERE a.child_id IN ({','.join('?' * len(kid_ids)) or 'NULL'}) AND a.category != 'inappropriate' ORDER BY a.id DESC LIMIT 20",
            kid_ids,
        ).fetchall()
        flags = c.execute(
            f"SELECT f.*, ch.name FROM review_flags f JOIN children ch ON ch.id=f.child_id "
            f"WHERE f.child_id IN ({','.join('?' * len(kid_ids)) or 'NULL'}) AND f.status='open' ORDER BY f.id DESC LIMIT 60",
            kid_ids,
        ).fetchall()
        votes: dict[int, list[dict]] = defaultdict(list)
        for r in c.execute("SELECT * FROM word_votes ORDER BY id").fetchall():
            votes[r["word_id"]].append({"voter": r["voter"], "verdict": r["verdict"], "suggestion": r["suggestion"]})
        summaries = {
            r["child_id"]: r["text"]
            for r in c.execute(
                "SELECT child_id, text FROM memory WHERE kind='summary' ORDER BY id"
            ).fetchall()
        }

    items = {it["id"]: it for it in core.items_for(cl["subject"], class_id)}
    per = {iid: {"first": {}, "dialect_words": defaultdict(int), "outcomes": defaultdict(int)} for iid in items}
    stu = {
        k["id"]: {
            "id": k["id"], "name": k["name"], "avatar": k["avatar"], "language": k["language"],
            "class_language": languages.pair(k["language"], cl["language"])[1].code,
            "turns": 0, "last_active": None, "latest": {}, "latest_ask": {}, "home_words": set(),
            "answers": 0, "correct": 0,
        } for k in kids
    }
    for row in turns:
        p = per.get(row["item_id"])
        s = stu.get(row["child_id"])
        if p is None or s is None:
            continue
        s["turns"] += 1
        s["last_active"] = row["created_at"]
        if row["stage"] == "ask":
            p["first"][row["child_id"]] = row["kind"]   # latest answer to "what is this?" decides the bucket
            s["latest_ask"][row["item_id"]] = row["kind"]
        if row["kind"] == "dialect" and row["word"]:
            p["dialect_words"][f"{row['word']} ({row['dialect']})"] += 1
            s["home_words"].add(row["word"])
        if row["outcome"]:
            p["outcomes"][row["outcome"]] += 1
            s["latest"][row["item_id"]] = row["outcome"]

    by_game: dict[str, dict] = defaultdict(lambda: {"answers": 0, "correct": 0})
    for g in games:
        s = stu.get(g["child_id"])
        if s is None:
            continue
        s["answers"] += 1
        s["correct"] += g["correct"]
        if not s["last_active"] or g["created_at"] > s["last_active"]:
            s["last_active"] = g["created_at"]
        by_game[g["game"]]["answers"] += 1
        by_game[g["game"]]["correct"] += g["correct"]

    out_items = []
    for iid, it in items.items():
        p = per[iid]
        firsts = list(p["first"].values())
        buckets = {
            "knows_both": firsts.count("textbook"),
            "concept_not_word": firsts.count("dialect"),
            "not_yet": firsts.count("unknown"),
        }
        need = buckets["concept_not_word"] + 2 * buckets["not_yet"] + p["outcomes"].get("stumbled", 0)
        out_items.append({
            "id": iid, "emoji": it["emoji"], "textbook": it["textbook"], "meaning": it["meaning"],
            "buckets": buckets,
            "dialect_words": dict(sorted(p["dialect_words"].items(), key=lambda kv: -kv[1])),
            "mastered": p["outcomes"].get("mastered", 0), "stumbled": p["outcomes"].get("stumbled", 0),
            "pre_teach_score": need,
        })
    out_items.sort(key=lambda x: -x["pre_teach_score"])

    students = []
    needs_support, quiet_achievers = [], []
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for s in stu.values():
        lat = s["latest"]
        acc = round(s["correct"] / s["answers"] * 100) if s["answers"] else None
        stuck = [items[i]["textbook"] for i, o in lat.items() if o == "stumbled" and i in items]
        gap = [items[i]["textbook"] for i, kd in s["latest_ask"].items() if kd == "dialect" and lat.get(i) != "mastered" and i in items]
        idle_days = None
        if s["last_active"]:
            idle_days = (now - datetime.strptime(s["last_active"], "%Y-%m-%d %H:%M:%S")).days
        reasons = []
        if acc is not None and s["answers"] >= 6 and acc < 50:
            reasons.append(f"Game accuracy only {acc}%")
        if len(stuck) >= 3:
            reasons.append(f"Stuck on {len(stuck)} words")
        if len(gap) >= 3:
            reasons.append(f"Knows the idea but not the school word for {len(gap)} words")
        if idle_days is not None and idle_days >= 5:
            reasons.append(f"Hasn't played for {idle_days} days")
        if s["turns"] + s["answers"] == 0:
            reasons.append("Joined but hasn't started yet")
        brief = {"id": s["id"], "name": s["name"], "avatar": s["avatar"]}
        if reasons:
            needs_support.append({**brief, "reasons": reasons})
        elif acc is not None and s["answers"] >= 8 and acc >= 80 and s["turns"] <= 3:
            quiet_achievers.append({**brief, "note": f"{acc}% in games but has hardly spoken to Chintu. Encourage them to speak up."})
        pts = db.points(s["id"])
        students.append({
            "id": s["id"], "name": s["name"], "avatar": s["avatar"], "language": s["language"],
            "class_language": s["class_language"],
            "flags": [{"id": f["id"], "kind": f["kind"], "said": f["said"], "note": f["note"]} for f in flags if f["child_id"] == s["id"]],
            "unknown_words": [{"heard": r["heard"], "word": items[r["item_id"]]["textbook"]} for r in pending
                              if r["child_id"] == s["id"] and r["item_id"] in items],
            "turns": s["turns"], "last_active": s["last_active"], "accuracy": acc, "game_answers": s["answers"],
            "points": pts["total"], "level": pts["title"], "gap_words": gap,
            "mastered": sum(1 for o in lat.values() if o == "mastered"),
            "stuck_on": stuck,
            "home_words": sorted(s["home_words"])[:6],
            "memory": summaries.get(s["id"], ""),
        })
    students.sort(key=lambda x: x["name"].lower())

    return {
        "class": {"id": cl["id"], "name": cl["name"], "subject": cl["subject"], "code": cl["code"], "language": cl["language"]},
        "children": len(kids),
        "items": out_items,
        "students": students,
        "review": [
            {"id": f["id"], "child": f["name"], "kind": f["kind"], "said": f["said"], "note": f["note"], "at": f["created_at"],
             "emoji": core.ITEMS[f["item_id"]]["emoji"] if f["item_id"] in core.ITEMS else "",
             "word": core.ITEMS[f["item_id"]]["textbook"] if f["item_id"] in core.ITEMS else ""}
            for f in flags
        ],
        "safety": [{"id": a["id"], "child": a["name"], "category": a["category"], "quote": a["quote"], "at": a["created_at"]} for a in alerts],
        "insights": {"needs_support": needs_support, "quiet_achievers": quiet_achievers},
        "games": {g: {**v, "accuracy": round(v["correct"] / v["answers"] * 100)} for g, v in by_game.items()},
        "new_words": [
            {"id": r["id"], "item_id": r["item_id"], "textbook": core.ITEMS[r["item_id"]]["textbook"],
             "heard": r["heard"], "source": r["source"], "who": r["who"], "votes": votes.get(r["id"], [])}
            for r in pending if r["item_id"] in items
        ],
    }


class Review(BaseModel):
    approve: bool
    dialect: str | None = None


@router.post("/new-words/{word_id}")
def review_word(word_id: int, rv: Review):
    with db.connect() as c:
        cur = c.execute(
            "UPDATE new_words SET status=?, dialect=? WHERE id=? AND status='pending'",
            ("approved" if rv.approve else "rejected", rv.dialect, word_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "no pending word with that id")
    return {"ok": True}
