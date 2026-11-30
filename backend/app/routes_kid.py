"""Everything the child's side of Bolona needs: join a class, profile + elders, diary, greeting, and the game turn."""
import asyncio

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from . import ai, config, core, db, game, languages, lines, memory, style
from .matcher import match

router = APIRouter(prefix="/api")

AVATARS = ["🦁", "🐘", "🦚", "🐒", "🐯", "🐄", "🦜", "🐢", "🐼", "🦊"]
STAGES = ("ask", "explain", "practice", "home_word")


# ---------- shared helpers ----------

def child_langs(child: dict, class_id: str | None):
    """(home boli, class language). Chintu talks in the home boli; the school words are in the language the TEACHER
    set for the class (a child without a class uses their own choice, else the language that goes with their boli)."""
    code = child.get("class_language")
    if class_id:
        with db.connect() as c:
            row = c.execute("SELECT language FROM classes WHERE id=?", (class_id,)).fetchone()
        if row and row["language"]:
            code = row["language"]
    return languages.pair(child["language"], code)


def get_child(child_id: str) -> dict:
    with db.connect() as c:
        row = c.execute("SELECT * FROM children WHERE id=?", (child_id,)).fetchone()
    if not row:
        raise HTTPException(404, "child not found, please join a class again")
    return dict(row)


def class_subject(class_id: str | None) -> str | None:
    if not class_id:
        return None
    with db.connect() as c:
        row = c.execute("SELECT subject FROM classes WHERE id=?", (class_id,)).fetchone()
    return row["subject"] if row else None


async def hear(audio_b64: str | None, text: str | None, lang: languages.Lang, hints: list[str]) -> str:
    """Turn the request into a transcript: audio via Gemini/Groq/Wispr, or typed text (mock mode / fallback)."""
    if audio_b64 and not config.MOCK_MODE:
        try:
            return await ai.transcribe(audio_b64, lang, hints)
        except ai.AIError as e:
            raise HTTPException(502, f"Speech service failed: {e}")
    if text is not None:
        return text
    if config.MOCK_MODE:
        raise HTTPException(400, "Mock mode (no GEMINI_API_KEY / GROQ_API_KEY): send `text` instead of audio")
    raise HTTPException(400, "send audio_b64 or text")


def kid_payload(child_id: str) -> dict:
    child = get_child(child_id)
    with db.connect() as c:
        classes = c.execute(
            "SELECT cl.id, cl.name, cl.subject, cl.language, cl.code, t.name AS teacher FROM enrollments e "
            "JOIN classes cl ON cl.id=e.class_id JOIN teachers t ON t.id=cl.teacher_id WHERE e.child_id=? ORDER BY cl.name",
            (child_id,),
        ).fetchall()
        elders = c.execute("SELECT * FROM elders WHERE child_id=? ORDER BY id", (child_id,)).fetchall()
    return {
        "id": child["id"], "name": child["name"], "avatar": child["avatar"], "language": child["language"],
        "class_language": languages.pair(child["language"], child["class_language"])[1].code,
        "points": db.points(child_id),
        "guardian_token": child["guardian_token"],
        "classes": [dict(r) for r in classes],
        "elders": [dict(r) for r in elders],
    }


# ---------- static lookups ----------

@router.get("/languages")
def list_languages():
    return [
        {"code": l.code, "name": l.name, "native": l.native, "tts": l.tts, "level": l.level}
        for l in languages.LANGUAGES
    ]


@router.get("/subjects")
def list_subjects():
    return core.SUBJECTS


# ---------- join / profile ----------

class JoinIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    class_code: str = Field(default="", max_length=16)   # optional: children can sign up without a class
    avatar: str = "🦁"
    language: str = "hi"            # the language/boli spoken at home
    class_language: str | None = None   # the language taught in class (default: follows the home language)
    child_id: str | None = None   # present when an existing child joins one more class (another subject)
    consent: bool = True          # a parent or teacher agreed (the sign-up screen asks)


@router.post("/kid/join")
def join(j: JoinIn):
    code = j.class_code.strip().upper()
    if not j.consent and not j.child_id:
        raise HTTPException(400, "A parent or teacher must say yes before a child signs up.")
    with db.connect() as c:
        cl = None
        if code:
            cl = c.execute("SELECT * FROM classes WHERE code=?", (code,)).fetchone()
            if not cl:
                raise HTTPException(404, "Class code not found. Check it with your teacher (like BOL-7K2P), or leave it empty to play on your own.")
        elif j.child_id:
            raise HTTPException(400, "Enter a class code to join a class.")
        child_id = j.child_id
        if child_id and c.execute("SELECT 1 FROM children WHERE id=?", (child_id,)).fetchone():
            pass
        else:
            import secrets

            child_id = db.new_id()
            c.execute(
                "INSERT INTO children (id, name, avatar, language, guardian_token, class_language, consent_at) VALUES (?,?,?,?,?,?, datetime('now'))",
                (child_id, j.name.strip(), j.avatar if j.avatar in AVATARS else AVATARS[0], languages.get(j.language).code,
                 secrets.token_urlsafe(12), languages.pair(j.language, j.class_language)[1].code if j.class_language else None),
            )
        if cl:
            c.execute("INSERT OR IGNORE INTO enrollments (child_id, class_id) VALUES (?,?)", (child_id, cl["id"]))
    return {"kid": kid_payload(child_id), "class_id": cl["id"] if cl else None}


class ProfileIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40)
    avatar: str | None = None
    language: str | None = None
    class_language: str | None = None


@router.get("/kid/{child_id}")
def kid_profile(child_id: str):
    return kid_payload(child_id)


@router.put("/kid/{child_id}")
def update_profile(child_id: str, p: ProfileIn):
    get_child(child_id)
    with db.connect() as c:
        if p.name:
            c.execute("UPDATE children SET name=? WHERE id=?", (p.name.strip(), child_id))
        if p.avatar in AVATARS:
            c.execute("UPDATE children SET avatar=? WHERE id=?", (p.avatar, child_id))
        if p.language:
            c.execute("UPDATE children SET language=? WHERE id=?", (languages.get(p.language).code, child_id))
        if p.class_language:
            c.execute("UPDATE children SET class_language=? WHERE id=?", (languages.pair(None, p.class_language)[1].code, child_id))
    return kid_payload(child_id)


class ElderIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    relation: str = Field(min_length=1, max_length=30)   # Dadi, Nana, Mummy, Papa...
    phone: str | None = Field(default=None, max_length=20)
    language: str = "hi"


@router.post("/kid/{child_id}/elders")
def add_elder(child_id: str, e: ElderIn):
    get_child(child_id)
    with db.connect() as c:
        c.execute(
            "INSERT INTO elders (child_id, name, relation, phone, language) VALUES (?,?,?,?,?)",
            (child_id, e.name.strip(), e.relation.strip(), (e.phone or "").strip(), languages.get(e.language).code),
        )
    return kid_payload(child_id)


@router.delete("/kid/{child_id}/elders/{elder_id}")
def remove_elder(child_id: str, elder_id: int):
    with db.connect() as c:
        c.execute("DELETE FROM elders WHERE id=? AND child_id=?", (elder_id, child_id))
    return kid_payload(child_id)


@router.get("/kid/{child_id}/diary")
def diary(child_id: str):
    """Chintu's diary: stamps for every word the child (or a grandparent) taught him."""
    get_child(child_id)
    with db.connect() as c:
        rows = c.execute(
            "SELECT kind, text, created_at FROM memory WHERE child_id=? AND kind IN ('home_word','elder_word','learned') "
            "ORDER BY id DESC LIMIT 60",
            (child_id,),
        ).fetchall()
    stamps = []
    for r in rows:
        if r["kind"] == "elder_word":
            word, who, tb = (r["text"].split("|") + ["", ""])[:3]
            stamps.append({"kind": "elder", "word": word, "who": who, "textbook": tb, "at": r["created_at"]})
        elif r["kind"] == "home_word":
            word, _, tb = r["text"].partition(" = ")
            stamps.append({"kind": "home", "word": word, "textbook": tb, "at": r["created_at"]})
        else:
            stamps.append({"kind": "learned", "word": r["text"], "at": r["created_at"]})
    facts = memory.context(child_id).get("facts", [])
    return {"stamps": stamps, "facts": facts}


# ---------- lesson items ----------

@router.get("/items")
def items(child_id: str, class_id: str | None = None):
    child = get_child(child_id)
    home, cls = child_langs(child, class_id or None)
    lang = home   # Chintu speaks the home boli; `cls` is the language of the school words
    out = []
    ordered, status = memory.priority_order(child_id, core.items_for(class_subject(class_id), class_id or None, child_id))
    pending = [it for it in ordered if status[it["id"]] == "homework"]
    homework_only = bool(pending)
    for it in (pending or ordered):
        v = core.view(it, cls, home)
        example = next((w for ws in v["dialects"].values() for w in ws if w != v["textbook"]), None)
        sents = it.get("sentences", {})
        sentence = sents.get("en") if cls.lesson == "en" else sents.get("hi")
        out.append({
            "id": v["id"], "emoji": v["emoji"], "textbook": v["textbook"], "meaning": v["meaning"],
            "chapter": v["chapter"], "home_example": example, "sentence": sentence,
            "custom": bool(it.get("custom")), "kind": it.get("kind"), "status": status[it["id"]], "homework": db.homework_for_item(it["id"]),
        })
    from .routes_chat import chat_ready

    return {"items": out, "q_ask": lines.get(lang.lesson)["q_ask"], "lang": {"code": lang.code, "tts": lang.tts},
            "chat_ready": chat_ready(lang), "homework_only": homework_only}


# ---------- proactive greeting: Chintu speaks first ----------

class GreetIn(BaseModel):
    child_id: str
    class_id: str | None = None


@router.post("/greet")
async def greet(g: GreetIn):
    child = get_child(g.child_id)
    home, cls = child_langs(child, g.class_id)
    lang = home   # Chintu speaks the home boli; `cls` is the language of the school words
    L = lines.get(lang.lesson)
    ctx = memory.context(g.child_id)
    name = child["name"]
    from .routes_chat import gate

    blocked = gate(g.child_id, lang)
    if blocked:
        return {"say": style.render(blocked, style.current(g.child_id)), "spoken": blocked, "item_id": None, "remembers": [], "blocked": True}

    word = (ctx["home_words"] or ctx["learned"] or [""])[0].split(" = ")[0]
    if child["sessions"] == 0:
        say = L["greet_new"].format(name=name)
    elif word:
        say = L["greet_back"].format(name=name, word=word)
    else:
        say = L["greet_back_plain"].format(name=name)

    # Anything a grandparent taught Chintu since the last visit: the "proactive update".
    elder_line = None
    if child["last_seen"]:
        with db.connect() as c:
            row = c.execute(
                "SELECT text FROM memory WHERE child_id=? AND kind='elder_word' AND created_at > ? ORDER BY id DESC LIMIT 1",
                (g.child_id, child["last_seen"]),
            ).fetchone()
        if row:
            w, who, _ = (row["text"].split("|") + ["", ""])[:3]
            elder_line = lines.get("en" if lang.lesson == "en" else "hi")["greet_elder"].format(elder=who, word=w)
    if elder_line:
        say = f"{say} {elder_line}"

    if lang.level == "ai" or (config.HAS_LLM and child["sessions"] > 0):
        try:   # the greeting must never wait long: fall back to the scripted line
            say = await asyncio.wait_for(ai.polish(say, lang, memory.render(ctx), purpose="warm greeting when the child opens the app"), 7)
        except asyncio.TimeoutError:
            pass

    next_id = memory.pick_next_item(g.child_id, g.class_id, core.items_for(class_subject(g.class_id), g.class_id, g.child_id))
    with db.connect() as c:
        c.execute("UPDATE children SET sessions=sessions+1, last_seen=datetime('now') WHERE id=?", (g.child_id,))
    memory.message(g.child_id, "chintu", say)
    return {"say": style.render(say, style.current(g.child_id)), "spoken": say, "item_id": next_id, "remembers": (ctx["home_words"] + ctx["learned"])[:6]}


# ---------- one game turn ----------

class TurnIn(BaseModel):
    child_id: str = Field(min_length=1, max_length=64)
    class_id: str | None = None
    item_id: str
    stage: str = "ask"
    tries: int = 0
    home_word: str | None = None
    audio_b64: str | None = None   # 16 kHz mono WAV, base64
    text: str | None = None        # mock mode / typed fallback


@router.post("/turn")
async def turn(t: TurnIn, background: BackgroundTasks):
    child = get_child(t.child_id)
    item = core.ITEMS.get(t.item_id)
    if not item:
        raise HTTPException(404, "unknown item")
    if t.stage not in STAGES:
        raise HTTPException(400, "bad stage")

    home, cls = child_langs(child, t.class_id)
    lang = home   # Chintu speaks the home boli; `cls` is the language of the school words
    v = core.view(item, cls, home)
    approved = db.approved_variants(item["id"], v["word_lang"])
    heard = await hear(t.audio_b64, t.text, lang, core.dictionary_for(v, approved))

    m = match(heard, v, approved)
    r = game.step(lines.get(lang.lesson), v, t.stage, t.tries, heard, m, t.home_word)
    say = r.say
    mem_text = memory.render(memory.context(t.child_id))
    if t.stage == "explain":
        nice = await ai.react(heard, lang, v["meaning"])
        if nice:
            say = f"{nice} {say}"
    if lang.level == "ai":
        say = await ai.polish(say, lang, mem_text)

    with db.connect() as c:
        c.execute(
            "INSERT INTO turns (child_id,class_id,item_id,lang,stage,heard,kind,word,dialect,outcome) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (t.child_id, t.class_id, item["id"], lang.code, t.stage, heard, m.kind, m.word, m.dialect, r.outcome),
        )
        confirmed_unknown = (t.stage == "ask" and r.next_stage != "ask") or r.save_new_word
        if m.kind == "unknown" and heard.strip() and confirmed_unknown:
            exists = c.execute(
                "SELECT 1 FROM new_words WHERE item_id=? AND heard=? AND status='pending' AND class_id IS ?",
                (item["id"], heard.strip(), t.class_id),
            ).fetchone()
            if not exists:
                db.add_new_word(c, item["id"], heard.strip(), v["word_lang"], t.class_id, t.child_id)

    # Memory: what was said, and what this child now knows / still finds hard.
    memory.message(t.child_id, "child", heard)
    memory.message(t.child_id, "chintu", say)
    if m.kind == "dialect" and m.word:
        memory.add(t.child_id, "home_word", f"{m.word} = {v['textbook']}", item["id"])
    if r.save_new_word:
        memory.add(t.child_id, "home_word", f"{heard.strip()} = {v['textbook']}", item["id"])
    if r.outcome == "mastered":
        memory.add(t.child_id, "learned", v["textbook"], item["id"])
    elif r.outcome == "stumbled":
        memory.add(t.child_id, "struggle", v["textbook"], item["id"])
    background.add_task(memory.after_turn, t.child_id, lang, v["meaning"], heard, t.stage)

    next_tries = t.tries + 1 if r.next_stage == t.stage else 0
    return {
        "heard": heard,
        "match": {"kind": m.kind, "word": m.word, "dialect": m.dialect, "score": round(m.score)},
        "say": say,
        "next_stage": r.next_stage,
        "tries": next_tries,
        "home_word": r.home_word,
        "outcome": r.outcome,
    }


# ---------- settings: everything Chintu has saved about this child ----------

@router.get("/kid/{child_id}/memory")
def my_memory(child_id: str):
    child = get_child(child_id)
    ctx = memory.context(child_id)
    with db.connect() as c:
        msgs = c.execute(
            "SELECT role, text, created_at FROM messages WHERE child_id=? ORDER BY id DESC LIMIT 40", (child_id,)
        ).fetchall()
        n = lambda sql: c.execute(sql, (child_id,)).fetchone()[0]  # noqa: E731
        counts = {
            "memories": n("SELECT COUNT(*) FROM memory WHERE child_id=?"),
            "messages": n("SELECT COUNT(*) FROM messages WHERE child_id=?"),
            "answers": n("SELECT COUNT(*) FROM turns WHERE child_id=?"),
            "mastered": n("SELECT COUNT(DISTINCT item_id) FROM turns WHERE child_id=? AND outcome='mastered'"),
        }
        elder_rows = c.execute(
            "SELECT text, created_at FROM memory WHERE child_id=? AND kind='elder_word' ORDER BY id DESC", (child_id,)
        ).fetchall()
    elder_words = []
    for r in elder_rows:
        w, who, tb = (r["text"].split("|") + ["", ""])[:3]
        elder_words.append({"word": w, "who": who, "textbook": tb, "at": r["created_at"]})
    return {
        "name": child["name"], "sessions": child["sessions"], "last_seen": child["last_seen"],
        "summary": ctx.get("summary", ""), "learned": ctx.get("learned", []), "home_words": ctx.get("home_words", []),
        "struggles": ctx.get("struggles", []), "facts": ctx.get("facts", []), "elder_words": elder_words,
        "messages": [{"role": m["role"], "text": m["text"], "at": m["created_at"]} for m in reversed(msgs)],
        "counts": counts,
    }


@router.delete("/kid/{child_id}/memory")
def clear_memory(child_id: str):
    """Forget everything Chintu remembers (chat history + memory). Progress counts for the teacher stay."""
    get_child(child_id)
    with db.connect() as c:
        c.execute("DELETE FROM memory WHERE child_id=?", (child_id,))
        c.execute("DELETE FROM messages WHERE child_id=?", (child_id,))
        c.execute("UPDATE children SET sessions=0 WHERE id=?", (child_id,))
    return {"ok": True}


@router.delete("/kid/{child_id}")
def delete_everything(child_id: str):
    """Delete the child's profile and all of their data."""
    get_child(child_id)
    with db.connect() as c:
        for table in ("memory", "messages", "turns", "elders", "enrollments"):
            c.execute(f"DELETE FROM {table} WHERE child_id=?", (child_id,))
        c.execute("DELETE FROM new_words WHERE child_id=?", (child_id,))
        c.execute("DELETE FROM children WHERE id=?", (child_id,))
    return {"ok": True}


@router.get("/kid/{child_id}/dictionary")
def wispr_dictionary(child_id: str):
    """Every textbook + home-word form for this child's language, to paste into Wispr Flow's Dictionary
    so dictation recognises dialect words instead of 'correcting' them (same idea as the API's dictionary_context)."""
    kid = get_child(child_id)
    home, cls = child_langs(kid, None)
    words: list[str] = []
    for it in core.ITEMS.values():
        v = core.view(it, cls, home)
        words.append(v["textbook"])
        words += [w for ws in v["dialects"].values() for w in ws]
        words += [w for ws in db.approved_variants(it["id"], v["word_lang"]).values() for w in ws]
    return {"words": list(dict.fromkeys(words))}
