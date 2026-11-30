"""Conversation endpoints: Chintu opens a topic, the child chats, and everything is safety-checked and remembered."""
import asyncio

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from . import ai, chat, config, core, db, languages, lines, memory, safety, style
from .matcher import match
from .routes_kid import child_langs, get_child, hear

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
    home, cls = child_langs(child, b.class_id)
    lang = home   # Chintu speaks the home boli; `cls` is the language of the school words
    blocked = gate(b.child_id, lang)
    if blocked:
        return {"say": style.render(blocked, style.current(b.child_id)), "spoken": blocked, "blocked": True}
    v = core.view(item, cls, home)
    concept = item.get("kind") == "concept"
    say = chat.scripted_open_concept(lang.lesson, v) if concept else chat.scripted_open(lang.lesson, v)
    with db.connect() as c:
        if not concept and c.execute("SELECT 1 FROM turns WHERE child_id=? AND item_id=? AND outcome='mastered'", (b.child_id, item["id"])).fetchone():
            say = chat.scripted_open_again(lang.lesson, v)   # a revision: "remember, you taught me this?"
    if config.HAS_LLM and (lang.level in ("ai", "dialect") or lang.lesson not in ("hi", "en") or child["sessions"] > 1):
        try:
            say = await asyncio.wait_for(ai.polish(say, lang, memory.render(memory.context(b.child_id)), purpose="opening a friendly chat about a picture"), 7)
        except asyncio.TimeoutError:
            pass
    memory.message(b.child_id, "chintu", say)
    memory.add(b.child_id, "topic", f"{v['emoji']} {v['meaning']}", item["id"])
    return {"say": style.render(say, style.current(b.child_id)), "spoken": say, "blocked": False, "step": 0}


class TurnIn(BaseModel):
    child_id: str = Field(min_length=1, max_length=64)
    class_id: str | None = None
    item_id: str
    step: int = 0
    tries: int = 0
    home_word: str | None = None
    audio_b64: str | None = None
    text: str | None = None
    typed: bool = False        # True when the child typed it (not spoken): used to learn how they write


@router.post("/turn")
async def turn(t: TurnIn, background: BackgroundTasks):
    child = get_child(t.child_id)
    item = core.ITEMS.get(t.item_id)
    if not item:
        raise HTTPException(404, "unknown topic")
    home, cls = child_langs(child, t.class_id)
    lang = home   # Chintu speaks the home boli; `cls` is the language of the school words
    L = lines.get(lang.lesson)
    pref = style.current(t.child_id)   # native script or Roman (Hinglish): how this child writes
    blocked = gate(t.child_id, lang)
    if blocked:
        return {"say": style.render(blocked, pref), "spoken": blocked, "blocked": True, "done": True, "step": t.step, "tries": 0, "heard": "", "learned": []}

    v = core.view(item, cls, home)
    approved = db.approved_variants(item["id"], v["word_lang"])
    heard = await hear(t.audio_b64, t.text, lang, core.dictionary_for(v, approved))

    if t.typed and heard.strip():
        pref = style.update(t.child_id, heard)   # studies the child's typing; switches after 5 of the last 6 messages

    def show(text: str) -> str:
        return style.render(text, pref)

    # ---- safety first, with or without an LLM ----
    category = safety.classify(heard)
    if category in ("self_harm", "abuse_risk"):
        alert = raise_alert(child, t.class_id, category, heard, background)
        say = safety.text(lang.lesson, "crisis_child")
        memory.message(t.child_id, "child", heard)
        memory.message(t.child_id, "chintu", say)
        return {"say": show(say), "spoken": say, "heard": heard, "done": True, "step": t.step, "tries": 0, "home_word": t.home_word,
                "safety": alert, "learned": [], "match": {"kind": "unknown", "word": None}}
    if category == "inappropriate":
        say = safety.text(lang.lesson, "redirect")
        with db.connect() as c:
            c.execute("INSERT INTO safety_alerts (child_id, class_id, category, quote, status) VALUES (?,?,?,?, 'logged')",
                      (t.child_id, t.class_id, category, heard.strip()[:300]))
        memory.message(t.child_id, "chintu", say)
        return {"say": show(say), "spoken": say, "heard": "…", "done": False, "step": t.step, "tries": t.tries, "home_word": t.home_word,
                "learned": [], "match": {"kind": "unknown", "word": None}}

    m = match(heard, v, approved)
    mem_ctx = memory.context(t.child_id)
    home_word, done, next_step, tries = t.home_word, False, t.step + 1, 0
    new_homes: list[str] = []
    facts: list[str] = []
    concerns: list[str] = []
    say = None

    concept = item.get("kind") == "concept"
    hw = db.homework_for_item(item["id"]) if item.get("custom") else None
    llm_ok = False
    if config.HAS_LLM:
        history = mem_ctx.get("recent", []) + [f"child: {heard}"]
        known = [w for ws in v["dialects"].values() for w in ws if w != v["textbook"]][:4]
        try:
            r = await asyncio.wait_for(chat.converse(lang, cls, child["name"], v, memory.render(mem_ctx), history, t.step, known, item.get("note", ""), concept, (hw or {}).get("games")), 20)
        except asyncio.TimeoutError:
            r = None
        if r:
            say, done, facts, concerns = r["reply"], r["topic_done"], r["facts"], r["concerns"]
            llm_ok = True
            # the LLM must not invent words: only keep a home word the child really said, and not from a question or a guess
            if concept:
                r["home_words"] = []
            new_homes = [] if chat.uncertain(heard) else [w for w in r["home_words"] if chat.is_real_word(w) and chat.grounded(w, heard)]
            if not safety.reply_is_safe(say):
                say, done, llm_ok = safety.text(lang.lesson, "redirect"), False, False
    if say is None and concept:
        gl = ", ".join(chat.GAME_LABELS.get(g, g) for g in (hw or {}).get("games", []))
        say = f"{v['textbook']}: {item.get('note') or v['meaning']}" + (f" 🎮 Now play: {gl}!" if gl else "")
        done = True
    if say is None:
        if lang.lesson in ("hi", "en"):
            s = chat.scripted_reply(lang.lesson, v, t.step, heard, m.kind, m.word, t.home_word, L, t.tries)
            say, next_step, tries, home_word, done = s["say"], s["step"], s["tries"], s["home_word"], s["done"]
            if t.step == 1 and tries == 0 and m.kind == "unknown" and home_word:
                new_homes = [home_word]
        else:
            say = L["retry_ask"]
            next_step = t.step
    if llm_ok and concept:
        done = t.step >= 3 or (done and t.step >= 2)
    elif llm_ok and lang.lesson in ("hi", "en"):   # keep the LLM on the plan: it must share the school word, and not drag on
        S = chat.script_for(lang.lesson)
        if t.step >= 3:
            w = chat.scripted_reply(lang.lesson, v, 2, heard, m.kind, m.word, home_word or (new_homes[0] if new_homes else None), L, 0)
            say, done = w["say"], True
        elif t.step == 2 and v["textbook"] not in say:
            say = f"{say} {S['reveal_line'].format(tb=v['textbook'])}"
        if t.step < 2:
            done = False   # the school word has not been shared yet
    if not concept and lang.lesson in ("hi", "en") and t.step <= 1 and chat.denial(heard):
        # "no / I don't have it / I don't know": never ask the same thing again. Say it's fine and move to the next part.
        S = chat.script_for(lang.lesson)
        concept = v.get("concept_q") if lang.lesson == "hi" and v.get("concept_q") else S["concept"]
        say, next_step, tries, done, new_homes, home_word = f"{S['skip']} {concept}", 2, 0, False, [], None
    if next_step >= MAX_STEPS:
        done = True

    # ---- learn: home words -> memory (+ teacher/family check if the app doesn't know the word yet) ----
    learned = []
    flagged_other: set[str] = set()   # one flag per mix-up per turn, even if the AI lists the word twice
    for hw in new_homes:
        hm = match(hw, v, approved)
        if hm.kind == "unknown":
            other = core.find_other(hw, item["id"], cls, home)
            if other and other["id"] in flagged_other:
                continue
            if other:   # not a new home word: the child named a DIFFERENT thing. Teacher reviews it; never saved as a word.
                flagged_other.add(other["id"])
                db.add_flag(t.child_id, t.class_id, item["id"], "confusion", hw,
                            f"Said “{hw}”, which means {other['meaning']} ({other['textbook']}), not {v['meaning']} ({v['textbook']})")
                continue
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
    for note in concerns:
        db.add_flag(t.child_id, t.class_id, item["id"], "ai_concern", heard, note)

    outcome = "mastered" if (m.kind == "textbook" and t.step >= 1) else ("knew_textbook" if m.kind == "textbook" else None)
    if outcome == "mastered":
        memory.add(t.child_id, "learned", v["textbook"], item["id"])
    if done and item.get("custom") and outcome is None:
        outcome = "covered"   # the teacher's word / concept has been talked through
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

    return {"heard": heard, "say": show(say), "spoken": say, "script": pref, "step": next_step, "tries": tries, "home_word": home_word, "done": done,
            "learned": learned, "match": {"kind": m.kind, "word": m.word}, "outcome": outcome}
