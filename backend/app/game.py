"""Chintu's conversation for one picture.

  ask ──textbook──▶ home_word ──▶ done (knew_textbook)
   │
   ├──dialect───▶ explain ──▶ practice ──textbook──▶ done (mastered)
   │                              └──miss x2──▶ done (stumbled)
   └──unknown x2─▶ practice (word revealed)

Stateless on the server: the client sends back `stage`, `tries` and `home_word`.
Lines come from `lines.get(lang)`, so the same flow runs in every supported language.
"""
from dataclasses import dataclass

from .matcher import Match

MAX_TRIES = 2


@dataclass
class Reply:
    say: str                    # what Chintu says (shown + spoken via TTS)
    next_stage: str | None      # None = round finished
    outcome: str | None = None  # mastered | knew_textbook | stumbled
    home_word: str | None = None
    save_new_word: bool = False


def step(L: dict[str, str], item: dict, stage: str, tries: int, heard: str, m: Match, home_word: str | None) -> Reply:
    tb = item["textbook"]

    if stage == "ask":
        if m.kind == "textbook":
            return Reply(L["ok_tb"].format(tb=tb), "home_word")
        if m.kind == "dialect":
            if item.get("funny"):
                say = f"{m.word}? {item['funny']} मुझे समझाओ ना!"
            else:
                say = L["dial_generic"].format(w=m.word)
            return Reply(say, "explain", home_word=m.word)
        if tries + 1 < MAX_TRIES:
            return Reply(L["confirm"].format(heard=heard) if heard.strip() else L["retry_ask"], "ask")
        return Reply(L["reveal"].format(tb=tb), "practice")

    if stage == "explain":
        return Reply(L["explain"].format(home=home_word or heard, tb=tb), "practice", home_word=home_word)

    if stage == "practice":
        if m.kind == "textbook":
            both = f"{home_word} · {tb}" if home_word else tb
            return Reply(L["mastered"].format(both=both), None, outcome="mastered")
        if tries + 1 < MAX_TRIES:
            return Reply(L["retry_prac"].format(tb=tb), "practice", home_word=home_word)
        return Reply(L["stumbled"].format(tb=tb), None, outcome="stumbled")

    if stage == "home_word":
        if m.kind == "dialect":
            return Reply(L["hw_dialect"].format(w=m.word), None, outcome="knew_textbook")
        if m.kind == "textbook":
            return Reply(L["hw_tb"].format(tb=tb), None, outcome="knew_textbook")
        if tries + 1 < MAX_TRIES and heard.strip():
            return Reply(L["confirm"].format(heard=heard), "home_word")
        return Reply(L["hw_new"].format(heard=heard), None, outcome="knew_textbook", save_new_word=bool(heard.strip()))

    raise ValueError(f"unknown stage {stage!r}")
