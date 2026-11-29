"""Match what the child said against the textbook word and known dialect forms.

The speech model may return any Indic script ("छाता", "ছাতা", "છત્રી") or Roman ("chhata"), with spelling
drift. Everything is reduced to a rough phonetic Roman key, then fuzzy-matched.
"""
import re
from dataclasses import dataclass

from indic_transliteration import sanscript
from rapidfuzz import fuzz

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
# (unicode block, transliteration scheme) for every Indic script we accept.
SCRIPTS = [
    (re.compile(r"[ऀ-ॿ]"), sanscript.DEVANAGARI),
    (re.compile(r"[ঀ-৿]"), sanscript.BENGALI),
    (re.compile(r"[਀-੿]"), sanscript.GURMUKHI),
    (re.compile(r"[઀-૿]"), sanscript.GUJARATI),
    (re.compile(r"[଀-୿]"), sanscript.ORIYA),
    (re.compile(r"[஀-௿]"), sanscript.TAMIL),
    (re.compile(r"[ఀ-౿]"), sanscript.TELUGU),
    (re.compile(r"[ಀ-೿]"), sanscript.KANNADA),
    (re.compile(r"[ഀ-ൿ]"), sanscript.MALAYALAM),
]
MATCH_THRESHOLD = 80
SAME_WORD_THRESHOLD = 85


def phonetic_key(text: str, flap: str = "r") -> str:
    t = text.strip()
    scheme = next((sch for rx, sch in SCRIPTS if rx.search(t)), None)
    if scheme:
        t = sanscript.transliterate(t, scheme, sanscript.ITRANS)
        t = t.replace(".D", flap)                    # ड़/ढ़ are written "r" or "d" in Roman: larka/ladka, per/ped
        t = t.replace("M", "n").replace(".N", "n")   # anusvara / chandrabindu: meMDhaka -> menDhaka
        t = re.sub(r"(?<=[^aeiouAIUEO\s])a(?=\s|$)", "", t)  # final schwa: subaha -> subah
    t = t.lower()
    t = t.replace("chh", "ch").replace("ee", "i").replace("oo", "u").replace("w", "v")
    t = re.sub(r"([aeiou])\1+", r"\1", t)            # aa -> a, ii -> i
    t = re.sub(r"[^a-z ]", "", t)
    return t.strip()


@dataclass
class Match:
    kind: str            # "textbook" | "dialect" | "unknown"
    word: str | None     # the curriculum word that matched (Devanagari)
    dialect: str | None  # which dialect, when kind == "dialect"
    score: float


def _candidates(text: str) -> list[str]:
    tokens = re.findall(r"[\wऀ-෿]+", text)
    cands = list(tokens)
    cands += [" ".join(tokens[i:i + 2]) for i in range(len(tokens) - 1)]
    return cands or [text]


def match(heard: str, item: dict, extra_variants: dict[str, list[str]] | None = None) -> Match:
    """`extra_variants` = teacher-approved words, {dialect: [words]}."""
    targets: list[tuple[str, str, str | None]] = [("textbook", item["textbook"], None)]
    dialects = {d: list(ws) for d, ws in item.get("dialects", {}).items()}
    for d, ws in (extra_variants or {}).items():
        dialects.setdefault(d, []).extend(ws)
    tb_key = phonetic_key(item["textbook"])
    for d, words in dialects.items():
        for w in words:
            # A dialect form that sounds like the textbook word (पाणी ~ पानी, छत्री ~ छतरी)
            # isn't a different word for the child to learn, so count it as textbook.
            if fuzz.ratio(phonetic_key(w), tb_key) < SAME_WORD_THRESHOLD:
                targets.append(("dialect", w, d))

    best = Match("unknown", None, None, 0.0)
    for cand in _candidates(heard):
        ck = phonetic_key(cand)
        if not ck:
            continue
        for kind, word, dialect in targets:
            score = max(fuzz.ratio(ck, phonetic_key(word, "r")), fuzz.ratio(ck, phonetic_key(word, "d")))
            # Prefer textbook on ties so a correct answer is never marked as dialect.
            if score > best.score or (score == best.score and kind == "textbook"):
                best = Match(kind, word, dialect, score)
    if best.score < MATCH_THRESHOLD:
        return Match("unknown", None, None, best.score)
    return best
