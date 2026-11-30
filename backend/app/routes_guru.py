"""Boli Guru: Chintu "phones" a grandparent / parent, asks what they call classroom words, and learns them.

This is a *simulated* call that runs in the browser (free). A real telephone leg (Twilio / Exotel IVR) is a paid
service; the turn logic below is exactly what a phone webhook would call, so it can be swapped in later.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import ai, config, core, db, languages, lines, memory
from .matcher import match
from .routes_kid import class_subject, get_child, hear

router = APIRouter(prefix="/api/guru")
CALL_ITEMS = 3


def _elder(child_id: str, elder_id: int) -> dict:
    with db.connect() as c:
        row = c.execute("SELECT * FROM elders WHERE id=? AND child_id=?", (elder_id, child_id)).fetchone()
    if not row:
        raise HTTPException(404, "elder not found")
    return dict(row)


def _item_card(item_id: str, lang: languages.Lang) -> dict:
    v = core.view(core.ITEMS[item_id], lang)
    return {"id": v["id"], "emoji": v["emoji"], "textbook": v["textbook"], "meaning": v["meaning"]}


class StartIn(BaseModel):
    child_id: str
    elder_id: int
    class_id: str | None = None


@router.post("/start")
async def start(b: StartIn):
    child = get_child(b.child_id)
    elder = _elder(b.child_id, b.elder_id)
    lang = languages.get(elder["language"])
    L = lines.get("en" if lang.lesson == "en" else "hi")
    items = core.items_for(class_subject(b.class_id), b.class_id, b.child_id)
    first = memory.pick_next_item(b.child_id, b.class_id, items)
    ids = [it["id"] for it in items]
    start_at = ids.index(first) if first in ids else 0
    queue = [ids[(start_at + i) % len(ids)] for i in range(min(CALL_ITEMS, len(ids)))]
    card = _item_card(queue[0], lang)
    say = L["guru_open"].format(elder=elder["name"], name=child["name"]) + " " + L["guru_ask"].format(tb=card["textbook"])
    if lang.level == "ai":
        say = await ai.polish(say, lang, "", purpose="phoning a grandparent to ask a word")
    return {"say": say, "queue": queue, "step": 0, "item": card, "elder": {"name": elder["name"], "relation": elder["relation"]}}


class TurnIn(BaseModel):
    child_id: str
    elder_id: int
    class_id: str | None = None
    queue: list[str]
    step: int = 0
    tries: int = 0
    audio_b64: str | None = None
    text: str | None = None


@router.post("/turn")
async def guru_turn(b: TurnIn):
    child = get_child(b.child_id)
    elder = _elder(b.child_id, b.elder_id)
    if not (0 <= b.step < len(b.queue)) or b.queue[b.step] not in core.ITEMS:
        raise HTTPException(400, "bad call state")
    lang = languages.get(elder["language"])
    L = lines.get("en" if lang.lesson == "en" else "hi")
    item = core.ITEMS[b.queue[b.step]]
    v = core.view(item, lang)
    approved = db.approved_variants(item["id"], v["word_lang"])
    heard = await hear(b.audio_b64, b.text, lang, core.dictionary_for(v, approved))

    m = match(heard, v, approved)
    word = heard.strip()
    if m.kind == "unknown" and b.tries == 0 and word:
        # Insist once before treating it as a new word: "are you sure, did I hear wrong?"
        say = L["guru_confirm"].format(heard=heard)
        if lang.level == "ai":
            say = await ai.polish(say, lang, "", purpose="politely double-checking a word")
        return {"heard": heard, "match": {"kind": "unknown", "word": None}, "say": say, "step": b.step,
                "done": False, "item": _item_card(item["id"], lang), "tries": 1, "mock_mode": config.MOCK_MODE}
    if m.kind == "unknown":
        say = L["guru_new"].format(heard=heard)
    else:
        word = m.word or word
        say = L["guru_known"].format(w=word)

    if word:
        # The elder's word goes to Chintu's diary right away, and to the teacher for approval if it is new.
        memory.add(b.child_id, "elder_word", f"{word}|{elder['name']}|{v['textbook']}", item["id"])
        if m.kind == "unknown":
            with db.connect() as c:
                db.add_new_word(c, item["id"], word, v["word_lang"], b.class_id, b.child_id, "elder", elder["name"])
    memory.message(b.child_id, "child", f"[{elder['name']}] {heard}")

    nxt = b.step + 1
    done = nxt >= len(b.queue)
    if done:
        say += " " + L["guru_bye"].format(elder=elder["name"], name=child["name"])
        card = None
    else:
        card = _item_card(b.queue[nxt], lang)
        say += " " + L["guru_ask"].format(tb=card["textbook"])
    if lang.level == "ai":
        say = await ai.polish(say, lang, "", purpose="phone call with a grandparent")

    return {
        "heard": heard, "match": {"kind": m.kind, "word": word}, "say": say,
        "step": nxt, "done": done, "item": card, "tries": 0,
        "mock_mode": config.MOCK_MODE,
    }
