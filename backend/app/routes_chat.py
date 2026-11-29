"""Conversation endpoints: Chintu opens a topic, the child chats, and everything is safety-checked and remembered."""
import asyncio

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from . import ai, chat, config, core, db, languages, lines, memory, safety
from .matcher import match
from .routes_kid import get_child, hear

router = APIRouter(prefix="/api/chat")
MAX_STEPS = 7   # a topic never drags on: wrap up by this turn


def chat_ready(lang: languages.Lang) -> bool:
    """Real conversation needs an LLM key, or a scripted chat in this language (Hindi/English + boli)."""
    return config.HAS_LLM or lang.lesson in ("hi", "en")


def gate(child_id: str, lang: languages.Lang) -> str | None:
    """Parent controls: returns a fixed 'chintu is resting' line if chat is paused or today's limit is used up."""
    s = db.parent_settings(child_id)
    if not s["chat_enabled"]:
        return safety.text(lang.lesson, "paused")
    if s["daily_limit"] and db.child_turns_today(child_id) >= s["daily_limit"]:
        return safety.text(lang.lesson, "limit")
    return None


def _webhook(text: str) -> None:
    if config.ALERT_WEBHOOK_URL:
        try:
            httpx.post(config.ALERT_WEBHOOK_URL, json={"text": text, "content": text}, timeout=8)
        except httpx.HTTPError:
            pass


def raise_alert(child: dict, class_id: str | None, category: str, heard: str, background: BackgroundTasks) -> dict:
    """Record the alert and prepare the parent messages, each in that family member's own language."""
    with db.connect() as c:
        aid = c.execute(
            "INSERT INTO safety_alerts (child_id, class_id, category, quote) VALUES (?,?,?,?)",
            (child["id"], class_id, category, heard.strip()[:300]),
        ).lastrowid
        elders = [dict(r) for r in c.execute("SELECT * FROM elders WHERE child_id=?", (child["id"],)).fetchall()]
    kid_lesson = languages.get(child["language"]).lesson
    family = [{
        "name": e["name"], "relation": e["relation"], "phone": e["phone"],
        "text": safety.parent_alert(languages.get(e["language"]).lesson, child["name"], heard),
    } for e in elders]
    if not family:   # nobody saved yet: still give the child a message to show a grown-up
        family = [{"name": "", "relation": "", "phone": "", "text": safety.parent_alert(kid_lesson, child["name"], heard)}]
    background.add_task(_webhook, f"[Bolona safety alert · {category}] {child['name']}: {heard.strip()[:200]}")
    return {"id": aid, "category": category, "guardian_token": child["guardian_token"], "family": family,
            "helplines": [{"name": "Childline", "number": "1098"}, {"name": "Tele-MANAS", "number": "14416"}]}


class StartIn(BaseModel):
    child_id: str
    class_id: str | None = None
    item_id: str


@router.post("/start")
async def start(b: StartIn):
    child = get_child(b.child_id)
    item = core.ITEMS.get(b.item_id)
    if not item:
        raise HTTPException(404, "unknown topic")
    lang = languages.get(child["language"])
    blocked = gate(b.child_id, lang)
    if blocked:
        return {"say": blocked, "blocked": True}
    v = core.view(item, lang)
    say = chat.scripted_open(lang.lesson, v)
    if config.HAS_LLM and (lang.level == "ai" or lang.lesson not in ("hi", "en") or child["sessions"] > 1):
        try:
            say = await asyncio.wait_for(ai.polish(say, lang, memory.render(memory.context(b.child_id)), purpose="opening a friendly chat about a picture"), 7)
        except asyncio.TimeoutError:
            pass
    memory.message(b.child_id, "chintu", say)
    memory.add(b.child_id, "topic", f"{v['emoji']} {v['meaning']}", item["id"])
    return {"say": say, "blocked": False, "step": 0}


class TurnIn(BaseModel):
    child_id: str = Field(min_length=1, max_length=64)
    class_id: str | None = None
    item_id: str
    step: int = 0
    tries: int = 0
    home_word: str | None = None
    audio_b64: str | None = None
    text: str | None = None


@router.post("/turn")
async def turn(t: TurnIn, background: BackgroundTasks):
    child = get_child(t.child_id)
    item = core.ITEMS.get(t.item_id)
    if not item:
        raise HTTPException(404, "unknown topic")
    lang = languages.get(child["language"])
    L = lines.get(lang.lesson)
    blocked = gate(t.child_id, lang)
    if blocked:
        return {"say": blocked, "blocked": True, "done": True, "step": t.step, "tries": 0, "heard": "", "learned": []}

    v = core.view(item, lang)
    approved = db.approved_variants(item["id"], v["word_lang"])
    heard = await hear(t.audio_b64, t.text, lang, core.dictionary_for(v, approved))

    # ---- safety first, with or without an LLM ----
    category = safety.classify(heard)
    if category in ("self_harm", "abuse_risk"):
        alert = raise_alert(child, t.class_id, category, heard, background)
        say = safety.text(lang.lesson, "crisis_child")
        memory.message(t.child_id, "child", heard)
        memory.message(t.child_id, "chintu", say)
        return {"say": say, "heard": heard, "done": True, "step": t.step, "tries": 0, "home_word": t.home_word,
                "safety": alert, "learned": [], "match": {"kind": "unknown", "word": None}}
    if category == "inappropriate":
        say = safety.text(lang.lesson, "redirect")
        with db.connect() as c:
            c.execute("INSERT INTO safety_alerts (child_id, class_id, category, quote, status) VALUES (?,?,?,?, 'logged')",
                      (t.child_id, t.class_id, category, heard.strip()[:300]))
        memory.message(t.child_id, "chintu", say)
        return {"say": say, "heard": "…", "done": False, "step": t.step, "tries": t.tries, "home_word": t.home_word,
                "learned": [], "match": {"kind": "unknown", "word": None}}

    m = match(heard, v, approved)
    mem_ctx = memory.context(t.child_id)
    home_word, done, next_step, tries = t.home_word, False, t.step + 1, 0
    new_homes: list[str] = []
    facts: list[str] = []
    say = None

    if config.HAS_LLM:
        history = mem_ctx.get("recent", []) + [f"child: {heard}"]
        known = [w for ws in v["dialects"].values() for w in ws if w != v["textbook"]][:4]
        try:
            r = await asyncio.wait_for(chat.converse(lang, child["name"], v, memory.render(mem_ctx), history, t.step, known), 20)
        except asyncio.TimeoutError:
            r = None
        if r:
            say, done, facts = r["reply"], r["topic_done"], r["facts"]
            new_homes = r["home_words"]
            if not safety.reply_is_safe(say):
                say, done = safety.text(lang.lesson, "redirect"), False
    if say is None:
        if lang.lesson in ("hi", "en"):
            s = chat.scripted_reply(lang.lesson, v, t.step, heard, m.kind, m.word, t.home_word, L, t.tries)
            say, next_step, tries, home_word, done = s["say"], s["step"], s["tries"], s["home_word"], s["done"]
            if t.step == 1 and tries == 0 and m.kind == "unknown" and home_word:
                new_homes = [home_word]
        else:
            say = L["retry_ask"]
            next_step = t.step
    if next_step >= MAX_STEPS:
        done = True

    # ---- learn: home words -> memory (+ teacher/family check if the app doesn't know the word yet) ----
    learned = []
    for hw in new_homes:
        hm = match(hw, v, approved)
        if hm.kind == "unknown":
            with db.connect() as c:
                dup = c.execute("SELECT 1 FROM new_words WHERE item_id=? AND heard=? AND status='pending' AND child_id IS ?",
                                (item["id"], hw, t.child_id)).fetchone()
                if not dup:
                    db.add_new_word(c, item["id"], hw, v["word_lang"], t.class_id, t.child_id)
        memory.add(t.child_id, "home_word", f"{hw} = {v['textbook']}", item["id"])
        learned.append({"home": hw, "school": v["textbook"]})
        home_word = home_word or hw
    if m.kind == "dialect" and m.word:
        memory.add(t.child_id, "home_word", f"{m.word} = {v['textbook']}", item["id"])
        if not learned:
            learned.append({"home": m.word, "school": v["textbook"]})
    for f in facts:
        memory.add(t.child_id, "fact", f)

    outcome = "mastered" if (m.kind == "textbook" and t.step >= 1) else ("knew_textbook" if m.kind == "textbook" else None)
    if outcome == "mastered":
        memory.add(t.child_id, "learned", v["textbook"], item["id"])
    with db.connect() as c:
        c.execute(
            "INSERT INTO turns (child_id,class_id,item_id,lang,stage,heard,kind,word,dialect,outcome) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (t.child_id, t.class_id, item["id"], lang.code, "ask" if (t.step == 0 or m.kind != "unknown") else "chat",
             heard, m.kind, m.word, m.dialect, outcome),
        )
    memory.message(t.child_id, "child", heard)
    memory.message(t.child_id, "chintu", say)
    background.add_task(memory.maybe_summarize, t.child_id)

    return {"heard": heard, "say": say, "step": next_step, "tries": tries, "home_word": home_word, "done": done,
            "learned": learned, "match": {"kind": m.kind, "word": m.word}, "outcome": outcome}
