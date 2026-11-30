"""Chintu's memory of each child.

Everything said and learned is stored per child, so the next session (or the next Guru call) continues from
the same context with no break. Works without an LLM (it just uses game events); with a Gemini/Groq key it also
keeps a rolling summary and picks up small facts the child mentions ("we have a buffalo").
"""
import json

from . import ai, config, db
from .languages import Lang

SUMMARY_EVERY = 8  # messages


def add(child_id: str, kind: str, text: str, item_id: str | None = None) -> None:
    text = text.strip()
    if not text:
        return
    with db.connect() as c:
        dup = c.execute(
            "SELECT 1 FROM memory WHERE child_id=? AND kind=? AND text=?", (child_id, kind, text)
        ).fetchone()
        if not dup:
            c.execute("INSERT INTO memory (child_id, kind, text, item_id) VALUES (?,?,?,?)", (child_id, kind, text, item_id))


def message(child_id: str, role: str, text: str) -> None:
    with db.connect() as c:
        c.execute("INSERT INTO messages (child_id, role, text) VALUES (?,?,?)", (child_id, role, text))


def _recent(c, child_id: str, kind: str, n: int) -> list[str]:
    rows = c.execute(
        "SELECT text FROM memory WHERE child_id=? AND kind=? ORDER BY id DESC LIMIT ?", (child_id, kind, n)
    ).fetchall()
    return [r["text"] for r in rows]


def context(child_id: str) -> dict:
    with db.connect() as c:
        child = c.execute("SELECT * FROM children WHERE id=?", (child_id,)).fetchone()
        if not child:
            return {}
        summary = _recent(c, child_id, "summary", 1)
        msgs = c.execute(
            "SELECT role, text FROM messages WHERE child_id=? ORDER BY id DESC LIMIT 8", (child_id,)
        ).fetchall()
        return {
            "name": child["name"],
            "sessions": child["sessions"],
            "last_seen": child["last_seen"],
            "learned": _recent(c, child_id, "learned", 8),
            "home_words": _recent(c, child_id, "home_word", 8),
            "struggles": _recent(c, child_id, "struggle", 5),
            "facts": _recent(c, child_id, "fact", 6),
            "topics": _recent(c, child_id, "topic", 3),
            "elder_words": _recent(c, child_id, "elder_word", 5),
            "summary": summary[0] if summary else "",
            "recent": [f"{m['role']}: {m['text']}" for m in reversed(msgs)],
        }


def render(ctx: dict) -> str:
    """Compact text version of the memory, handed to the LLM."""
    if not ctx:
        return ""
    parts = [f"Child's name: {ctx['name']}; sessions so far: {ctx['sessions']}."]
    for key, label in (
        ("summary", "Summary"), ("learned", "Words they know"), ("home_words", "Home words they taught Chintu"),
        ("struggles", "Still finds hard"), ("facts", "About them"), ("topics", "Recent topics we chatted about"), ("elder_words", "Taught by family elders"),
    ):
        v = ctx.get(key)
        if v:
            parts.append(f"{label}: " + (v if isinstance(v, str) else "; ".join(v)) + ".")
    if ctx.get("recent"):
        parts.append("Last chat lines: " + " | ".join(ctx["recent"][-4:]))
    return " ".join(parts)


def item_status(child_id: str, items: list[dict]) -> dict[str, str]:
    """homework (teacher's word not mastered yet) | stumbled | new | mastered, for every item."""
    with db.connect() as c:
        rows = c.execute("SELECT item_id, outcome, MAX(id) AS last FROM turns WHERE child_id=? AND outcome IS NOT NULL GROUP BY item_id, outcome", (child_id,)).fetchall()
    last: dict[str, tuple[int, str]] = {}
    for r in rows:
        if r["item_id"] not in last or r["last"] > last[r["item_id"]][0]:
            last[r["item_id"]] = (r["last"], r["outcome"])
    out = {}
    for it in items:
        o = last.get(it["id"], (0, ""))[1]
        out[it["id"]] = ("homework" if it["id"].startswith("c_") and o not in ("mastered", "covered") else
                         "stumbled" if o == "stumbled" else "mastered" if o in ("mastered", "knew_textbook", "covered") else "new")
    return out


def priority_order(child_id: str, items: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """Teacher's homework words first (in the order the teacher added them), then words the child stumbled on, then new
    words, then older words for recall."""
    st = item_status(child_id, items)
    rank = {"homework": 0, "stumbled": 1, "new": 2, "mastered": 3}
    # inside the homework group a concept (Chintu explains it) comes before keyword cards
    return sorted(items, key=lambda it: (rank[st[it["id"]]], 0 if it.get("kind") == "concept" else 1)), st


def pick_next_item(child_id: str, class_id: str | None, items: list[dict]) -> str | None:
    """Proactive choice for Chintu's first question: retry a stumble, else something new, else recall the oldest win."""
    if not items:
        return None
    with db.connect() as c:
        rows = c.execute(
            "SELECT item_id, outcome, MAX(id) AS last, (julianday('now') - julianday(MAX(created_at))) AS age FROM turns "
            "WHERE child_id=? AND outcome IS NOT NULL GROUP BY item_id, outcome",
            (child_id,),
        ).fetchall()
    last_outcome: dict[str, tuple[int, str]] = {}
    for r in rows:
        if r["item_id"] not in last_outcome or r["last"] > last_outcome[r["item_id"]][0]:
            last_outcome[r["item_id"]] = (r["last"], r["outcome"])
    ages = {r["item_id"]: r["age"] for r in rows if r["outcome"] == "mastered"}
    items, st = priority_order(child_id, items)
    pending = [it for it in items if st[it["id"]] == "homework"]
    if pending:   # the teacher's homework comes first, and only that, until it is done
        return pending[0]["id"]
    ids = [it["id"] for it in items]
    for iid in ids:   # the teacher's own words come first until the child has mastered them
        if iid.startswith("c_") and last_outcome.get(iid, (0, ""))[1] != "mastered":
            return iid
    for iid in ids:
        if last_outcome.get(iid, (0, ""))[1] == "stumbled":
            return iid
    for iid in ids:   # spaced revision: something mastered 2+ days ago comes back (at most once a day per word)
        if last_outcome.get(iid, (0, ""))[1] == "mastered" and ages.get(iid, 0) >= 2:
            return iid
    for iid in ids:
        if iid not in last_outcome:
            return iid
    return min(ids, key=lambda i: last_outcome[i][0])


async def after_turn(child_id: str, lang: Lang, concept: str, child_said: str, stage: str) -> None:
    """Background work after a turn: pull out small facts from the child's explanation and refresh the summary."""
    if not config.HAS_LLM:
        return
    try:
        if stage == "explain" and len(child_said.split()) >= 3:
            raw = await ai.complete(
                "Extract up to 2 short, harmless personal facts or interests a child revealed (e.g. 'has a buffalo', "
                "'likes cricket'). Reply as JSON: {\"facts\": [\"...\"]}. Empty list if none.",
                f"Language: {lang.name}. Topic: {concept}. Child said: {child_said}",
                temperature=0.2, max_tokens=120, json_mode=True,
            )
            for f in json.loads(raw).get("facts", [])[:2]:
                add(child_id, "fact", str(f)[:120])
        await maybe_summarize(child_id)
    except (ai.AIError, ValueError, KeyError):
        pass  # memory enrichment is best-effort; the game never depends on it


async def maybe_summarize(child_id: str) -> None:
    """Every few messages, have the LLM refresh a short summary of the child so the next chat continues with no break."""
    if not config.HAS_LLM:
        return
    try:
        with db.connect() as c:
            last_sum = c.execute(
                "SELECT COALESCE(MAX(id),0) AS i FROM memory WHERE child_id=? AND kind='summary'", (child_id,)
            ).fetchone()["i"]
            n = c.execute("SELECT COUNT(*) AS n FROM messages WHERE child_id=?", (child_id,)).fetchone()["n"]
            done = c.execute(
                "SELECT COUNT(*) AS n FROM memory WHERE child_id=? AND kind='summary'", (child_id,)
            ).fetchone()["n"]
        if n >= SUMMARY_EVERY * (done + 1) or (last_sum == 0 and n >= SUMMARY_EVERY):
            ctx = context(child_id)
            text = await ai.complete(
                "Summarise, in at most 3 short English sentences, what this child has learned and how they like to "
                "learn, so a friendly tutor can continue next time with no break.",
                render(ctx), temperature=0.3, max_tokens=140,
            )
            with db.connect() as c:
                c.execute("INSERT INTO memory (child_id, kind, text) VALUES (?,?,?)", (child_id, "summary", text))
    except (ai.AIError, ValueError, KeyError):
        pass
