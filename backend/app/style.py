"""How a child writes, and Chintu writing back the same way.

Chintu keeps speaking the child's home boli (say Gujarati). What changes is the SCRIPT he types in: a child who types
Hinglish / Roman letters gets Roman letters back; a child who types in the native script gets that. He studies the
child first: after 5 of the last 6 typed messages are in the other style he switches, and he switches back the same way.
Only typed text counts (what the child says out loud has no script).
"""
import re

from indic_transliteration import sanscript

from . import db
from .matcher import SCRIPTS

WINDOW = 6   # look at the last 6 typed messages
NEED = 5     # ...and switch once 5 of them are in the other style

INDIC = re.compile(r"[ऀ-෿]")
LATIN = re.compile(r"[A-Za-z]")
INDIC_RUN = re.compile(r"[ऀ-෿]+")
SILENT_A_INSIDE = re.compile(r"([aeiou][^aeiou\s]{1,2})a(?=[^aeiou\s][aeiou])")
SILENT_A_END = re.compile(r"(?<=[^aeiou\s])a(?=[^a-z]|$)")


def classify(text: str) -> str | None:
    """'r' = Roman letters (Hinglish), 'n' = native script, None = not enough letters to tell."""
    ind, lat = len(INDIC.findall(text or "")), len(LATIN.findall(text or ""))
    if ind + lat < 2:
        return None
    return "n" if ind > lat else "r"


def current(child_id: str) -> str:
    with db.connect() as c:
        row = c.execute("SELECT script_pref FROM children WHERE id=?", (child_id,)).fetchone()
    return (row["script_pref"] if row and row["script_pref"] else "native")


def update(child_id: str, typed_text: str) -> str:
    """Record one typed message and return the script Chintu should write in now ('native' or 'roman')."""
    with db.connect() as c:
        row = c.execute("SELECT script_pref, script_hist FROM children WHERE id=?", (child_id,)).fetchone()
        if not row:
            return "native"
        pref, hist = row["script_pref"] or "native", row["script_hist"] or ""
        kind = classify(typed_text)
        if kind:
            hist = (hist + kind)[-WINDOW:]
            if pref == "native" and hist.count("r") >= NEED:
                pref = "roman"
            elif pref == "roman" and hist.count("n") >= NEED:
                pref = "native"
            c.execute("UPDATE children SET script_pref=?, script_hist=? WHERE id=?", (pref, hist, child_id))
    return pref


# ---------- native script -> casual Roman ("Hinglish") ----------
_REPLACE = [
    (".Dh", "rh"), (".D", "r"), ("Ch", "chh"), ("Sh", "sh"), ("~N", "n"), ("~n", "n"), ("GY", "gy"), ("jJN", "gy"), ("kSh", "ksh"),
    ("R^i", "ri"), ("L^i", "li"), (".N", "n"), (".n", "n"), (".h", ""), ("M", "n"), ("H", "h"),
    ("A", "aa"), ("I", "i"), ("U", "u"), ("E", "e"), ("O", "o"),
]


def _tidy(t: str) -> str:
    for a, b in _REPLACE:
        t = t.replace(a, b)
    t = re.sub(r"[^\x00-\x7f]", "", t).lower()
    for _ in range(2):   # drop the silent 'a' the way people actually write: kahate -> kahte, subaha -> subah
        t = SILENT_A_INSIDE.sub(r"\1", t)
    return SILENT_A_END.sub("", t)


def _scheme(word: str):
    return next((sch for rx, sch in SCRIPTS if rx.search(word)), None)


def romanize(text: str) -> str:
    """Rewrite any Indic-script words in `text` in Roman letters; everything else (emoji, digits, English) is untouched."""
    def conv(m):
        w = m.group(0)
        sch = _scheme(w)
        if not sch:
            return w
        return _tidy(sanscript.transliterate(w, sch, sanscript.ITRANS)).replace("|", ".")
    return INDIC_RUN.sub(conv, text or "")


def render(text: str, pref: str) -> str:
    """What the child sees: the same sentence, in the script they write in."""
    return romanize(text) if pref == "roman" else text
