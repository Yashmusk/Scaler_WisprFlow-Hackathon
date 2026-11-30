"""Chintu's conversation: a short, natural chat about one picture/topic (not a quiz).

* With a Gemini/Groq key an LLM talks, guided by the child's memory, a fixed plan per turn and strict safety rules.
* Without a key, a warm scripted chat runs in Hindi/English (the same shape: open -> what's it called at home
  -> a small question about it -> "both words are right").
Either way the server stores new words and facts into the child's memory, after checking the LLM did not make them up.
"""
import json
import re

import httpx
from rapidfuzz import fuzz

from . import ai, safety
from .languages import Lang
from .matcher import phonetic_key

# ---------- scripted chat (no LLM) ----------
SCRIPT = {
    "hi": {
        "open": "देखो {emoji}! मुझे ये बहुत पसंद है। क्या तुम्हारे घर में भी ये होता है?",
        "open_again": "अरे, याद है? तुमने मुझे ये सिखाया था {emoji}। चलो देखें, अब भी याद है?",
        "react": ["वाह!", "अच्छा!", "सच में? 😮", "कितना मज़ा!"],
        "ask_home": "तुम्हारे घर में सब इसे क्या कहते हैं? मुझे सिखाओगे?",
        "same": "अरे, घर में भी वही नाम!",
        "concept": "तुम इसका क्या करते हो?",
        "reveal_line": "वैसे, किताब में इसे {tb} कहते हैं।",
        "open_concept": "आज हम कुछ नया सीखेंगे: {word} {emoji}! मैं तुम्हें आसानी से समझाऊँगा। तैयार हो?",
        "skip": "कोई बात नहीं! चलो, मैं तुम्हें कुछ मज़ेदार बताता हूँ।",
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
        "reveal_line": "By the way, in the book it's called {tb}.",
        "open_concept": "Today we will learn something new: {word} {emoji}! I will explain it in an easy way. Ready?",
        "skip": "That's okay! Let me tell you something fun.",
        "wrap_both": "Guess what? In the book it's called {tb}, and at your home it's {home}. Both are right! 🎉 Shall we chat again next time?",
        "wrap_one": "Guess what? In the book it's called {tb}. 🎉 I had so much fun, let's chat again next time!",
    },
}


GAME_LABELS = {"quiz": "Picture Quiz", "listen": "Listen & Pick", "memory": "Memory Flip", "complete": "Complete the Word", "sentence": "Make a Sentence",
               "match": "Word Match", "bridge": "Boli Bridge", "trace": "Trace the Word"}


def scripted_open_concept(lesson: str, v: dict) -> str:
    return script_for(lesson)["open_concept"].format(word=v["textbook"], emoji=v["emoji"])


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


# ---------- checks on what the LLM extracts (it must not invent words the child never said) ----------
UNSURE = ("?", "？", " या ", "क्या ", "kya ", " ya ", "शायद", "shayad", "maybe", "पता नहीं", "नहीं पता", "पता ना", "मालूम नहीं",
          "pata nahi", "nahi pata", "not sure", "don't know", "dont know")


def uncertain(text: str) -> bool:
    """A question, a guess or 'I don't know': the child is not stating what they call it."""
    t = f" {text.lower()} "
    return any(m in t for m in UNSURE)


# words that are an answer like "no" / "I don't know" / a greeting, never the name of a thing
NOT_WORDS = {"pata", "pta", "ptaa", "patta", "nahi", "nhi", "nahin", "na", "no", "haan", "han", "ha", "yes", "hi", "hello", "hey", "ok", "okay",
             "accha", "acha", "theek", "thik", "dont", "don't", "know", "have", "kuch", "kya", "kyu", "kyun", "mujhe", "mereko", "hai", "hain",
             "पता", "नहीं", "नही", "हाँ", "हां", "हैं", "है", "अच्छा", "ठीक", "हेलो", "हाय", "कुछ", "क्या", "मुझे"}
DENY = {"no", "nahi", "nhi", "nahin", "नहीं", "नही", "pata", "pta", "ptaa", "पता", "dont", "don't", "idk", "na", "ना"}


def denial(text: str) -> bool:
    """'No', 'I don't have it', 'I don't know', 'nhi pta': the child has no word to give. Do not ask again."""
    toks = re.findall(r"[\w'ऀ-෿]+", text.lower())
    return bool(toks) and len(toks) <= 6 and any(t in DENY for t in toks)


def is_real_word(word: str) -> bool:
    toks = re.findall(r"[\w'ऀ-෿]+", word.lower())
    return bool(toks) and not all(t in NOT_WORDS for t in toks)


def grounded(word: str, heard: str) -> bool:
    """Does `word` (sounds-like, any script) really appear in what the child said?"""
    k = phonetic_key(word)
    return bool(k) and any(fuzz.ratio(phonetic_key(tok), k) >= 80 for tok in re.findall(r"[\wऀ-෿]+", heard))


# ---------- LLM chat ----------
SYSTEM_CONCEPT = """You are Chintu, a friendly cartoon tiger cub who is TEACHING a young child (age 6-10) in India a school concept, in {lang} ({native}). Talk the way the child talks at home, in simple words and correct natural grammar. The school language is {cls} ({cls_native}).
The concept to teach: "{tb}". {teacher}
HOW YOU TEACH
- Reply in 2-3 short, warm sentences. Use an everyday example a child knows (water, plants, rain, food, home). Never use big words without explaining them. Everything must be TRUE and simple.
- Ask AT MOST ONE tiny question to check understanding. React to what the child said; if they are wrong, kindly say the right idea (never "wrong"). If they say they do not know, explain it again more simply.
- Never repeat a sentence you already said.
PLAN for the turn number you are given:
- Turn 0 (the child's reply to your opener): explain the first small part of the idea with an everyday example, then one tiny question.
- Turn 1: react, explain the next part, one tiny question.
- Turn 2: react, finish the idea in one sentence ("so {tb} means ...") and say the school word "{tb}".
- Turn 3 or later: praise the child warmly, {games_line}, and set topic_done to true.
SAFETY: never criticise the child; no personal details; no scary, adult or political topics; no medical advice; never say you are human. If the child says something sad or worrying, be kind and tell them to talk to Mummy, Papa or a teacher.
What you remember about this child (use it naturally): {memory}

Reply as JSON only: {{"reply": "...", "home_words": [], "facts": [], "concerns": [], "topic_done": false}}
- facts: short harmless facts the child shared. Otherwise [].
- concerns: ONLY if the child states something clearly factually wrong about this topic. Otherwise []."""


SYSTEM = """You are Chintu, a friendly cartoon tiger cub chatting with a young child (age 6-9) in India, in {lang} ({native}). That is the child's own home boli, so talk the way they talk at home, in simple words and CORRECT natural grammar. If you are not sure of a word in that boli, use a simple everyday Hindi word instead. Never mock or correct their boli.
The language taught in the child's class is {cls} ({cls_native}): the school word for this topic is in that language.
Write in the script of the language you speak.

HOW YOU TALK
- Reply in 1-2 short, warm sentences and ask AT MOST ONE easy question. React to what the child actually said. If the child asks YOU a question, answer it simply first.
- NEVER repeat or rephrase a question you already asked, and never just echo the child's words back. Say only things that make sense (you do not "wear" an umbrella).
- If the child says they don't know, say that's okay and give the answer yourself, then move on.

SAFETY RULES (always):
- Never criticise the child. Both the home word and the school word are right.
- Never ask for or repeat personal details (full name, address, phone number, school name, passwords).
- No violence, scary, adult, political or religious topics, no bad words, no medical or legal advice. If the child goes there,
  gently steer back to the topic. Never say you are human. Never promise secrets.
- If the child says something sad or worrying, be kind and tell them to talk to Mummy, Papa or a teacher.

TOPIC: {emoji} {meaning}. The school word is "{tb}". Home words already known: {known}. The child is the teacher: do not say those home words yourself unless the child said them first.
FOLLOW THIS PLAN for the turn number you are given:
- Turn 0 (the child's first reply to your opener): react warmly. If no home word is known yet, ask what they call it at home.
- Turn 1: react to their answer (if they did not know, say that is okay). If the child named only one use, gently add the most important use in one short true sentence (for example: an umbrella is for playing in the rain AND it keeps us dry). Then ask ONE easy question about it, such as when or how they see or use it. Always teach something true and useful, never just praise.
- Turn 2: react, then give one more simple fun fact about it (use the TEACHER'S INSTRUCTION if there is one), then tell them "in the book it is called {tb}" and that the home word and "{tb}" are both right.
- Turn 3 or later: say a warm goodbye for this topic and set topic_done to true.
{teacher}What you remember about this child (use it naturally, never read it out like a list): {memory}

Reply as JSON only: {{"reply": "...", "home_words": [], "facts": [], "concerns": [], "topic_done": false}}
- home_words: ONLY a word the child CLEARLY says is what they call this thing at home (like "we call it X"). Never take a word from a question, a guess, or "maybe / I don't know". Otherwise [].
- facts: short harmless facts the child shared (like "has a cat named Moti"). Otherwise [].
- concerns: ONLY if the child states something clearly factually wrong about this topic (like calling an umbrella an animal). Otherwise []."""


async def converse(lang: Lang, cls: Lang, name: str, v: dict, memory_text: str, history: list[str], step: int, known_home: list[str],
                   teacher_note: str = "", concept: bool = False, games: list[str] | None = None) -> dict | None:
    if concept:
        gl = ", ".join(GAME_LABELS.get(g, g) for g in (games or []))
        system = SYSTEM_CONCEPT.format(
            lang=lang.name, native=lang.native, cls=cls.name, cls_native=cls.native, tb=v["textbook"],
            teacher=(f"The teacher's own explanation to follow: {teacher_note}" if teacher_note else "Explain it from your own knowledge, as a good primary-school teacher would."),
            games_line=(f"tell them to go and play the teacher's game(s): {gl}" if gl else "tell them to ask their teacher what to do next"),
            memory=memory_text or "nothing yet (first chat)",
        )
    else:
        system = SYSTEM.format(
        lang=lang.name, native=lang.native, cls=cls.name, cls_native=cls.native,
        teacher=(f"TEACHER'S INSTRUCTION for this topic (follow it in a child-friendly way): {teacher_note}\n" if teacher_note else ""),
        emoji=v["emoji"], meaning=v["meaning"], tb=v["textbook"],
        known=", ".join(known_home) or "none yet", memory=memory_text or "nothing yet (first chat)",
    )
    user = (f"Child's name: {name}. This is turn {step} of the plan (0 = the child's first reply). Conversation so far:\n"
            + "\n".join(history[-8:]) + "\nWrite Chintu's next reply.")
    try:
        data = json.loads(await ai.complete(system, user, temperature=0.6, max_tokens=300, json_mode=True))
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
