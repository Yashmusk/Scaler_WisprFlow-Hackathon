import json
from collections import defaultdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, db, game, wispr
from .matcher import match

app = FastAPI(title="Boli Setu API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

CURRICULUM = json.loads(config.CURRICULUM_PATH.read_text(encoding="utf-8"))
ITEMS = {it["id"]: it for ch in CURRICULUM["chapters"] for it in ch["items"]}

db.init()


def dictionary_for(item: dict) -> list[str]:
    words = [item["textbook"]] + [w for ws in item["dialects"].values() for w in ws]
    words += [w for ws in db.approved_variants(item["id"]).values() for w in ws]
    return list(dict.fromkeys(words))


# ---------- child ----------

@app.get("/api/health")
def health():
    return {"ok": True, "mock_mode": config.MOCK_MODE}


@app.get("/api/curriculum")
def curriculum():
    return CURRICULUM


class TurnIn(BaseModel):
    child_id: str = Field(min_length=1, max_length=64)
    item_id: str
    stage: str = "ask"
    tries: int = 0
    home_word: str | None = None
    audio_b64: str | None = None   # 16 kHz mono WAV, base64
    text: str | None = None        # mock mode / typed fallback


@app.post("/api/turn")
async def turn(t: TurnIn):
    item = ITEMS.get(t.item_id)
    if not item:
        raise HTTPException(404, "unknown item")
    if t.stage not in ("ask", "explain", "practice", "home_word"):
        raise HTTPException(400, "bad stage")

    if t.audio_b64 and not config.MOCK_MODE:
        try:
            heard = await wispr.transcribe(t.audio_b64, dictionary_for(item))
        except wispr.WisprError as e:
            raise HTTPException(502, str(e))
    elif t.text is not None:
        heard = t.text
    elif config.MOCK_MODE:
        raise HTTPException(400, "Mock mode (no WISPR_API_KEY): send `text` instead of audio")
    else:
        raise HTTPException(400, "send audio_b64 or text")

    m = match(heard, item, db.approved_variants(item["id"]))
    r = game.step(item, t.stage, t.tries, heard, m, t.home_word)

    with db.connect() as c:
        c.execute(
            "INSERT INTO turns (child_id,item_id,stage,heard,kind,word,dialect,outcome) VALUES (?,?,?,?,?,?,?,?)",
            (t.child_id, item["id"], t.stage, heard, m.kind, m.word, m.dialect, r.outcome),
        )
        if m.kind == "unknown" and heard.strip() and t.stage in ("ask", "home_word"):
            exists = c.execute(
                "SELECT 1 FROM new_words WHERE item_id=? AND heard=? AND status='pending'", (item["id"], heard.strip())
            ).fetchone()
            if not exists:
                c.execute("INSERT INTO new_words (item_id, heard) VALUES (?,?)", (item["id"], heard.strip()))

    next_tries = t.tries + 1 if r.next_stage == t.stage else 0
    return {
        "heard": heard,
        "match": {"kind": m.kind, "word": m.word, "dialect": m.dialect, "score": round(m.score)},
        "say": r.say,
        "next_stage": r.next_stage,
        "tries": next_tries,
        "home_word": r.home_word,
        "outcome": r.outcome,
    }


# ---------- teacher ----------

@app.get("/api/dashboard")
def dashboard():
    with db.connect() as c:
        turns = c.execute("SELECT * FROM turns ORDER BY id").fetchall()
        pending = c.execute("SELECT * FROM new_words WHERE status='pending' ORDER BY id DESC").fetchall()

    per = {iid: {"first": {}, "dialect_words": defaultdict(int), "outcomes": defaultdict(int)} for iid in ITEMS}
    children = set()
    for row in turns:
        p = per.get(row["item_id"])
        if p is None:
            continue
        children.add(row["child_id"])
        if row["stage"] == "ask":
            # Each child's latest answer to "what is this?" decides their bucket for this word.
            p["first"][row["child_id"]] = row["kind"]
        if row["kind"] == "dialect" and row["word"]:
            p["dialect_words"][f"{row['word']} ({row['dialect']})"] += 1
        if row["outcome"]:
            p["outcomes"][row["outcome"]] += 1

    items = []
    for iid, it in ITEMS.items():
        p = per[iid]
        firsts = list(p["first"].values())
        buckets = {
            "knows_both": firsts.count("textbook"),
            "concept_not_word": firsts.count("dialect"),
            "not_yet": firsts.count("unknown"),
        }
        need = buckets["concept_not_word"] + 2 * buckets["not_yet"] + p["outcomes"].get("stumbled", 0)
        items.append({
            "id": iid,
            "emoji": it["emoji"],
            "textbook": it["textbook"],
            "meaning": it["meaning"],
            "buckets": buckets,
            "dialect_words": dict(sorted(p["dialect_words"].items(), key=lambda kv: -kv[1])),
            "mastered": p["outcomes"].get("mastered", 0),
            "stumbled": p["outcomes"].get("stumbled", 0),
            "pre_teach_score": need,
        })
    items.sort(key=lambda x: -x["pre_teach_score"])
    return {
        "children": len(children),
        "items": items,
        "new_words": [
            {"id": r["id"], "item_id": r["item_id"], "textbook": ITEMS[r["item_id"]]["textbook"], "heard": r["heard"]}
            for r in pending if r["item_id"] in ITEMS
        ],
    }


class Review(BaseModel):
    approve: bool
    dialect: str | None = None


@app.post("/api/new-words/{word_id}")
def review_word(word_id: int, rv: Review):
    with db.connect() as c:
        cur = c.execute(
            "UPDATE new_words SET status=?, dialect=? WHERE id=? AND status='pending'",
            ("approved" if rv.approve else "rejected", rv.dialect, word_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "no pending word with that id")
    return {"ok": True}


# ---------- Wispr streaming (Boli Guru, later) ----------

class TokenIn(BaseModel):
    client_id: str = Field(min_length=1, max_length=64)


@app.post("/api/wispr-token")
async def wispr_token(t: TokenIn):
    if config.MOCK_MODE:
        raise HTTPException(503, "No WISPR_API_KEY configured")
    try:
        return await wispr.mint_client_token(t.client_id)
    except wispr.WisprError as e:
        raise HTTPException(502, str(e))


# Serve the built frontend (npm run build) from the same server for one-command deploys.
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
