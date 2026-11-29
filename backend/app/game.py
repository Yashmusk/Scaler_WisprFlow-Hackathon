"""Chintu's conversation for one picture.

  ask ──textbook──▶ home_word ──▶ done (knew_textbook)
   │
   ├──dialect───▶ explain ──▶ practice ──textbook──▶ done (mastered)
   │                              └──miss x2──▶ done (stumbled)
   └──unknown x2─▶ practice (word revealed)

Stateless on the server: the client sends back `stage`, `tries` and `home_word`.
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


def step(item: dict, stage: str, tries: int, heard: str, m: Match, home_word: str | None) -> Reply:
    tb = item["textbook"]

    if stage == "ask":
        if m.kind == "textbook":
            return Reply(f"वाह! सही — {tb}! 🎉 और तुम्हारे घर में इसे क्या कहते हैं?", "home_word")
        if m.kind == "dialect":
            return Reply(f"{m.word}? {item['funny']} मुझे समझाओ ना!", "explain", home_word=m.word)
        if tries + 1 < MAX_TRIES:
            return Reply("हम्म... मुझे ठीक से सुनाई नहीं दिया। फिर से बोलो — ये क्या है?", "ask")
        return Reply(f"कोई बात नहीं! किताब में इसे {tb} कहते हैं। मेरे साथ बोलो — {tb}!", "practice")

    if stage == "explain":
        return Reply(
            f"अच्छा, अब समझा! 😄 तुम्हारे घर में इसे {home_word} कहते हैं — बहुत प्यारा शब्द है! "
            f"और तुम्हारी किताब में इसे {tb} कहते हैं। बोलो — {tb}!",
            "practice",
            home_word=home_word,
        )

    if stage == "practice":
        if m.kind == "textbook":
            both = f"{home_word} और {tb}" if home_word else tb
            return Reply(f"शाबाश! ⭐ अब तुम जानते हो: {both}!", None, outcome="mastered")
        if tries + 1 < MAX_TRIES:
            return Reply(f"लगभग! एक बार और — {tb}!", "practice", home_word=home_word)
        return Reply(f"कोई बात नहीं, अगले खेल में फिर से {tb} बोलेंगे! 🙌", None, outcome="stumbled")

    if stage == "home_word":
        if m.kind == "dialect":
            return Reply(f"अरे वाह! {m.word} — मैंने नया शब्द सीखा! ⭐", None, outcome="knew_textbook")
        if m.kind == "textbook":
            return Reply(f"अच्छा, घर में भी {tb}! बढ़िया ⭐", None, outcome="knew_textbook")
        return Reply(
            f"“{heard}” — नया शब्द! मैं ये तुम्हारी टीचर को बताऊँगा ✨",
            None,
            outcome="knew_textbook",
            save_new_word=bool(heard.strip()),
        )

    raise ValueError(f"unknown stage {stage!r}")
