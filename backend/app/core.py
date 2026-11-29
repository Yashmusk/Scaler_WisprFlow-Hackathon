"""Curriculum loading and per-language views of a picture."""
import json

from . import config
from .languages import Lang

CURRICULUM = json.loads(config.CURRICULUM_PATH.read_text(encoding="utf-8"))
SUBJECTS = CURRICULUM["subjects"]
ITEMS: dict[str, dict] = {}
for _ch in CURRICULUM["chapters"]:
    for _it in _ch["items"]:
        ITEMS[_it["id"]] = {**_it, "subject": _ch["subject"], "chapter": _ch["title"]}


def items_for_subject(subject: str | None) -> list[dict]:
    if not subject or subject == "all":
        return list(ITEMS.values())
    return [it for it in ITEMS.values() if it["subject"] == subject]


def view(item: dict, lang: Lang) -> dict:
    """The picture as seen in `lang`: textbook word, known home-word forms, and Hindi-only pun lines."""
    base = {k: item[k] for k in ("id", "emoji", "meaning", "subject", "chapter", "concept_q")}
    names = item.get("names", {}).get(lang.lesson)
    if lang.lesson == "hi" or not names:
        return {**base, "textbook": item["textbook"], "dialects": item["dialects"], "funny": item.get("funny"),
                "word_lang": "hi"}
    dialects = {f"{lang.lesson}-home": names["d"]} if names["d"] else {}
    return {**base, "textbook": names["t"], "dialects": dialects, "funny": None, "word_lang": lang.lesson}


def dictionary_for(v: dict, approved: dict[str, list[str]]) -> list[str]:
    words = [v["textbook"]] + [w for ws in v["dialects"].values() for w in ws]
    words += [w for ws in approved.values() for w in ws]
    return list(dict.fromkeys(words))
