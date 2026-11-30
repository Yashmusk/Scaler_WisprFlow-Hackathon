"""Curriculum loading and per-language views of a picture."""
import json

from . import config, languages
from .languages import Lang
from .matcher import match

CURRICULUM = json.loads(config.CURRICULUM_PATH.read_text(encoding="utf-8"))
SUBJECTS = CURRICULUM["subjects"]
ITEMS: dict[str, dict] = {}
for _ch in CURRICULUM["chapters"]:
    for _it in _ch["items"]:
        ITEMS[_it["id"]] = {**_it, "subject": _ch["subject"], "chapter": _ch["title"]}


def items_for_subject(subject: str | None) -> list[dict]:
    """The built-in curriculum for a subject (teacher-added words are separate: see items_for)."""
    base = [it for it in ITEMS.values() if not it.get("custom")]
    if not subject or subject == "all":
        return base
    return [it for it in base if it["subject"] == subject]


def items_for(subject: str | None, class_id: str | None = None, child_id: str | None = None) -> list[dict]:
    """What a child (or a class) works on: the teacher's own words first, then the subject's curriculum."""
    custom = [
        it for it in ITEMS.values()
        if it.get("custom") and class_id and it["class_id"] == class_id and (child_id is None or it["assigned_to"] in (None, child_id))
    ]
    return custom + items_for_subject(subject)


def register_custom(row) -> dict:
    """Turn a teacher's custom_items row into a lesson item so every game and chat can use it."""
    it = {
        "id": f"c_{row['id']}", "emoji": row["emoji"] or "📘", "textbook": row["word"], "meaning": row["meaning"] or row["word"],
        "dialects": {}, "funny": None, "concept_q": row["note"] or None, "names": {}, "sentences": {},
        "subject": "custom", "chapter": "Teacher's words", "custom": True, "note": row["note"] or "", "kind": row["kind"],
        "class_id": row["class_id"], "assigned_to": row["assigned_to"],
    }
    ITEMS[it["id"]] = it
    return it


def unregister_custom(custom_id: int) -> None:
    ITEMS.pop(f"c_{custom_id}", None)


def load_custom() -> None:
    from . import db

    with db.connect() as c:
        for row in c.execute("SELECT * FROM custom_items WHERE active=1").fetchall():
            register_custom(row)


def find_other(heard: str, exclude_id: str, lang: Lang, home: Lang | None = None) -> dict | None:
    """If what the child said is really the word for a DIFFERENT picture (a cat called an umbrella), return that item."""
    best = None
    # The child may say the class-language word, or the Hindi / boli word they use at home, so try both.
    for it in ITEMS.values():
        if it["id"] == exclude_id or it.get("custom"):
            continue
        for lg in dict.fromkeys([lang, languages.get("hi")]):
            v = view(it, lg, home)
            m = match(heard, v)
            if m.kind != "unknown" and (best is None or m.score > best[1]):
                best = (v, m.score)
    return best[0] if best else None


def view(item: dict, lang: Lang, home: Lang | None = None) -> dict:
    """The picture as seen by a child: textbook word in the CLASS language `lang`, plus the home-word forms
    (all Hindi-belt boli, and `home`'s own boli when the class language is different)."""
    base = {k: item[k] for k in ("id", "emoji", "meaning", "subject", "chapter", "concept_q")}
    names = item.get("names", {}).get(lang.lesson)
    if lang.lesson == "hi" or not names:
        v = {**base, "textbook": item["textbook"], "dialects": item["dialects"], "funny": item.get("funny"), "word_lang": "hi"}
    else:
        dialects = {f"{lang.lesson}-home": names["d"]} if names["d"] else {}
        v = {**base, "textbook": names["t"], "dialects": dialects, "funny": None, "word_lang": lang.lesson}
    if home and home.dialect and lang.lesson != "hi" and item.get("dialects", {}).get(home.dialect):
        v["dialects"] = {**v["dialects"], home.dialect: item["dialects"][home.dialect]}
    return v


def dictionary_for(v: dict, approved: dict[str, list[str]]) -> list[str]:
    words = [v["textbook"]] + [w for ws in v["dialects"].values() for w in ws]
    words += [w for ws in approved.values() for w in ws]
    return list(dict.fromkeys(words))
