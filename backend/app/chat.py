"""Chintu's conversation: a short, natural chat about one picture/topic (not a quiz).

* With a Gemini/Groq key an LLM talks, guided by the child's memory and strict safety rules.
* Without a key, a warm scripted chat runs in Hindi/English (the same shape: open -> what's it called at home
  -> a small question about it -> "both words are right").
Either way the server stores new words and facts into the child's memory.
"""
import json

import httpx

from . import ai, safety
from .languages import Lang

# ---------- scripted chat (no LLM) ----------
SCRIPT = {
    "hi": {
        "open": "देखो {emoji}! मुझे ये बहुत पसंद है। क्या तुम्हारे घर में भी ये होता है?",
        "open_again": "अरे, याद है? तुमने मुझे ये सिखाया था {emoji}। चलो देखें, अब भी याद है?",
        "react": ["वाह!", "अच्छा!", "सच में? 😮", "कितना मज़ा!"],
        "ask_home": "तुम्हारे घर में सब इसे क्या कहते हैं? मुझे सिखाओगे?",
        "same": "अरे, घर में भी वही नाम!",
        "concept": "तुम इसका क्या करते हो?",
        "wrap_both": "पता है? किताब में इसे {tb} कहते हैं, और तुम्हारे घर में {home}। दोनों सही हैं! 🎉 अगली बार फिर बात करेंगे?",
        "wrap_one": "पता है? किताब में इसे {tb} कहते हैं। 🎉 बहुत मज़ा आया, अगली बार फिर बात करेंगे?",
    },
    "en": {
        "open": "Look {emoji}! I really like this. Do you have one at home too?",
        "open_again": "Hey, remember? You taught me this {emoji}. Let's see if you still remember!",
        "react": ["Wow!", "Oh nice!", "Really? 😮", "That's fun!"],
        "ask_home": "What does everyone at home call it? Will you teach me?",
        "same": "Oh, the same name at home too!",
        "concept": "What do you do with it?",
        "wrap_both": "Guess what? In the book it's called {tb}, and at your home it's {home}. Both are right! 🎉 Shall we chat again next time?",
        "wrap_one": "Guess what? In the book it's called {tb}. 🎉 I had so much fun, let's chat again next time!",
    },
}


def script_for(lesson: str) -> dict:
    return SCRIPT.get(lesson) or SCRIPT["en"]


def scripted_open(lesson: str, v: dict) -> str:
    return script_for(lesson)["open"].format(emoji=v["emoji"])


def scripted_open_again(lesson: str, v: dict) -> str:
    return script_for(lesson)["open_again"].format(emoji=v["emoji"])


def scripted_reply(lesson: str, v: dict, step: int, heard: str, kind: str, matched: str | None, home_word: str | None,
                   L: dict, tries: int) -> dict:
    """Returns {say, step, tries, home_word, done}. `kind` is the matcher result for what the child said."""
    S = script_for(lesson)
    react = S["react"][step % len(S["react"])]
    tb = v["textbook"]
    concept = v.get("concept_q") if lesson == "hi" and v.get("concept_q") else S["concept"]

    if step == 0:
        return {"say": f"{react} {S['ask_home']}", "step": 1, "tries": 0, "home_word": None, "done": False}
    if step == 1:
        if kind == "unknown" and heard.strip() and tries == 0:   # insist once: "are you sure?"
            return {"say": L["confirm"].format(heard=heard), "step": 1, "tries": 1, "home_word": None, "done": False}
        if kind == "textbook":
            return {"say": f"{S['same']} {concept}", "step": 2, "tries": 0, "home_word": tb, "done": False}
        home = matched if kind == "dialect" and matched else heard.strip()
        return {"say": f"{react} {concept}", "step": 2, "tries": 0, "home_word": home or None, "done": False}
    home = home_word if home_word and home_word != tb else None
    wrap = S["wrap_both"].format(tb=tb, home=home) if home else S["wrap_one"].format(tb=tb)
    return {"say": f"{react} {wrap}", "step": step + 1, "tries": 0, "home_word": home_word, "done": True}


# ---------- LLM chat ----------
SYSTEM = """You are Chintu, a friendly cartoon tiger cub chatting with a young child (age 6-9) in India, in {lang} ({native}). That is the child's own home boli, so talk the way they talk at home, in simple words. If you are not sure of a word in that boli, use a simple everyday Hindi word instead. Never mock or correct their boli.
The language taught in the child's class is {cls} ({cls_native}): the school word for this topic is in that language.
Write in the script of the language you speak. Speak in simple, short, warm sentences (at most 2). Ask only ONE easy question at a time.

SAFETY RULES (always):
- Never criticise the child. Both the home word and the school word are right.
- Never ask for or repeat personal details (full name, address, phone number, school name, passwords).
- No violence, scary, adult, political or religious topics, no bad words, no medical or legal advice. If the child goes there,
  gently steer back to the topic. Never say you are human. Never promise secrets.
- If the child says something sad or worrying, be kind and tell them to talk to Mummy, Papa or a teacher.

GOAL for this chat topic: {emoji} {meaning} (school word: "{tb}"). In about 5-6 turns: chat naturally about it (what they do with it,
where they see it), learn what the child calls it at home if you don't know yet ({known}), gently share the school word, and
then say a warm goodbye for this topic and set topic_done to true. If you cannot understand a word the child says, ask ONCE
"are you sure? did I hear wrong?" before moving on.
{teacher}What you remember about this child (use it naturally, never read it out like a list): {memory}

Reply as JSON only: {{"reply": "...", "home_words": ["words the child used for this thing at home"], "facts": ["short harmless facts the child shared, e.g. has a cat named Moti"], "concerns": ["ONLY if the child states something clearly factually wrong about this topic, e.g. calls an umbrella an animal. Otherwise []"], "topic_done": false}}"""


async def converse(lang: Lang, cls: Lang, name: str, v: dict, memory_text: str, history: list[str], step: int, known_home: list[str],
                   teacher_note: str = "") -> dict | None:
    system = SYSTEM.format(
        lang=lang.name, native=lang.native, cls=cls.name, cls_native=cls.native,
        teacher=(f"TEACHER'S INSTRUCTION for this topic (follow it in a child-friendly way): {teacher_note}\n" if teacher_note else ""),
        emoji=v["emoji"], meaning=v["meaning"], tb=v["textbook"],
        known=", ".join(known_home) or "none yet", memory=memory_text or "nothing yet (first chat)",
    )
    user = f"Child's name: {name}. Turn number: {step}. Conversation so far:\n" + "\n".join(history[-8:]) + "\nWrite Chintu's next reply."
    try:
        data = json.loads(await ai.complete(system, user, temperature=0.8, max_tokens=300, json_mode=True))
    except (ai.AIError, httpx.HTTPError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("reply"), str) or not data["reply"].strip():
        return None
    words = [w for w in data.get("home_words", []) if isinstance(w, str)][:2]
    facts = [f for f in data.get("facts", []) if isinstance(f, str)][:2]
    return {
        "reply": data["reply"].strip(), "home_words": [w.strip()[:30] for w in words if w.strip()],
        "facts": [x for x in (safety.sanitize_fact(f) for f in facts) if x], "topic_done": bool(data.get("topic_done")),
        "concerns": [str(c)[:160] for c in data.get("concerns", []) if isinstance(c, str) and c.strip()][:2],
    }
