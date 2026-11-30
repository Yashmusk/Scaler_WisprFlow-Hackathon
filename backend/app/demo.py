"""One-click demo data, so a first-time visitor (say, a judge running docker compose) sees a populated class instead
of an empty dashboard. Safe to call many times: it only creates the demo class once."""
import json
import secrets

from . import core, db

DEMO_CODE = "BOL-DEMO"
DEMO_EMAIL = "demo@bolona.local"
KIDS = [("Aarav", "🦁", "bho"), ("Diya", "🦚", "gu"), ("Meera", "🐘", "mwr"), ("Kabir", "🐯", "mai")]


def _info(c, cl, tid: str) -> dict:
    kids = c.execute(
        "SELECT ch.id, ch.name, ch.avatar, ch.language FROM enrollments e JOIN children ch ON ch.id=e.child_id WHERE e.class_id=? ORDER BY ch.name",
        (cl["id"],),
    ).fetchall()
    return {"teacher_id": tid, "teacher": "Demo Teacher", "name": "Demo Teacher", "class_id": cl["id"], "code": DEMO_CODE,
            "students": [dict(k) for k in kids]}


def seed() -> dict:
    with db.connect() as c:
        t = c.execute("SELECT * FROM teachers WHERE email=?", (DEMO_EMAIL,)).fetchone()
        if t:
            tid = t["id"]
        else:
            tid = db.new_id()
            c.execute("INSERT INTO teachers (id, name, email) VALUES (?,?,?)", (tid, "Demo Teacher", DEMO_EMAIL))
        cl = c.execute("SELECT * FROM classes WHERE code=?", (DEMO_CODE,)).fetchone()
        if cl:
            return _info(c, cl, tid)

        cid = db.new_id()
        c.execute("INSERT INTO classes (id, teacher_id, name, subject, code, language) VALUES (?,?,?,?,?,?)",
                  (cid, tid, "Demo Class 3-A", "evs", DEMO_CODE, "hi"))
        ids: dict[str, str] = {}
        for name, avatar, lang in KIDS:
            kid = ids[name] = db.new_id()
            c.execute(
                "INSERT INTO children (id, name, avatar, language, guardian_token, sessions, last_seen, consent_at) "
                "VALUES (?,?,?,?,?,?, datetime('now'), datetime('now'))",
                (kid, name, avatar, lang, secrets.token_urlsafe(12), 3),
            )
            c.execute("INSERT INTO enrollments (child_id, class_id) VALUES (?,?)", (kid, cid))
        c.execute("INSERT INTO elders (child_id, name, relation, phone, language) VALUES (?,?,?,?,?)", (ids["Aarav"], "Kamla Devi", "Dadi", "", "hi"))

        def turn(name, item, stage, heard, kind, word=None, dialect=None, outcome=None):
            c.execute("INSERT INTO turns (child_id,class_id,item_id,lang,stage,heard,kind,word,dialect,outcome) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (ids[name], cid, item, "hi", stage, heard, kind, word, dialect, outcome))

        def game(name, g, results):
            for item, ok in results:
                c.execute("INSERT INTO game_results (child_id,class_id,game,item_id,correct,points) VALUES (?,?,?,?,?,?)",
                          (ids[name], cid, g, item, int(ok), 10 * int(ok)))

        def mem(name, kind, text, item=None):
            c.execute("INSERT INTO memory (child_id, kind, text, item_id) VALUES (?,?,?,?)", (ids[name], kind, text, item))

        def say(name, role, text):
            c.execute("INSERT INTO messages (child_id, role, text) VALUES (?,?,?)", (ids[name], role, text))

        # Aarav (Bhojpuri): knows the idea first, then the school word. A star pupil who talks a lot.
        turn("Aarav", "chhatri", "ask", "छाता", "dialect", "छाता", "bhojpuri")
        turn("Aarav", "chhatri", "chat", "छतरी", "textbook", "छतरी", None, "mastered")
        turn("Aarav", "ladka", "ask", "लड़का", "textbook", "लड़का", None, "knew_textbook")
        turn("Aarav", "billi", "ask", "मिनकी", "dialect", "मिनकी", "bhojpuri")
        turn("Aarav", "billi", "chat", "बिल्ली", "textbook", "बिल्ली", None, "mastered")
        game("Aarav", "quiz", [("chhatri", 1), ("ladka", 1), ("billi", 1), ("roti", 1), ("ped", 1), ("mendhak", 0)])
        game("Aarav", "match", [("chhatri", 1), ("ladka", 1), ("billi", 1), ("roti", 1)])
        for text in ("छतरी", "बिल्ली"):
            mem("Aarav", "learned", text)
        mem("Aarav", "home_word", "छाता = छतरी", "chhatri")
        mem("Aarav", "home_word", "मिनकी = बिल्ली", "billi")
        mem("Aarav", "fact", "has a buffalo named Kajri")
        mem("Aarav", "elder_word", "कुकुर|Kamla Devi|कुत्ता", "kutta")
        mem("Aarav", "summary", "Aarav loves animals and talks about his village. He now knows umbrella and cat in Hindi, and teaches Chintu Bhojpuri words.")
        say("Aarav", "chintu", "अरे Aarav! 🤗 तुमने मुझे छाता सिखाया था, याद है?")
        say("Aarav", "child", "हाँ, हमरा घरे छाता कहेला")

        # Diya (Gujarati): struggling. Shows up under "needs support".
        turn("Diya", "chhatri", "ask", "ખબર નથી", "unknown")
        for item in ("mendhak", "subah", "roti"):
            turn("Diya", item, "chat", "", "unknown", None, None, "stumbled")
        game("Diya", "quiz", [("chhatri", 0), ("ladka", 1), ("billi", 0), ("roti", 0), ("ped", 0), ("subah", 1)])
        mem("Diya", "struggle", "मेंढक")
        mem("Diya", "fact", "has a younger brother")

        # Meera (Marwari): scores well in games but hardly speaks. Shows up under "quiet achievers".
        turn("Meera", "ladka", "ask", "लड़का", "textbook", "लड़का", None, "knew_textbook")
        turn("Meera", "billi", "ask", "बिल्ली", "textbook", "बिल्ली", None, "knew_textbook")
        game("Meera", "quiz", [(i, 1) for i in ("chhatri", "ladka", "subah", "mendhak", "billi", "roti", "chand", "ped")])

        # Kabir (Maithili): calls an umbrella a cat (a review flag), and offers a new home word for the family to check.
        turn("Kabir", "chhatri", "ask", "billi", "unknown")
        turn("Kabir", "chhatri", "chat", "बरसाती", "unknown")
        game("Kabir", "memory", [("chhatri", 0), ("billi", 1), ("roti", 1)])
        c.execute("INSERT INTO review_flags (child_id,class_id,item_id,kind,said,note) VALUES (?,?,?,?,?,?)",
                  (ids["Kabir"], cid, "chhatri", "confusion", "billi", "Said “billi”, which means cat (बिल्ली), not umbrella (छतरी)"))
        wid = db.add_new_word(c, "chhatri", "बरसाती", "hi", cid, ids["Kabir"])
        c.execute("INSERT INTO word_votes (word_id, voter, verdict) VALUES (?,?,?)", (wid, "Dadi", "correct"))

        # Homework: two games and a keyword. Aarav has finished and submitted; Diya has started.
        due = c.execute("SELECT date('now','+3 day')").fetchone()[0]
        note = "Talk about what we wear in the rain and how it is different from an umbrella"
        hid = c.execute(
            "INSERT INTO homework (class_id, teacher_id, title, note, games, due) VALUES (?,?,?,?,?,?)",
            (cid, tid, "बारिश का दिन", note, json.dumps(["quiz", "trace"]), due),
        ).lastrowid
        cur = c.execute(
            "INSERT INTO custom_items (class_id, teacher_id, word, meaning, emoji, kind, note, homework_id) VALUES (?,?,?,?,?,?,?,?)",
            (cid, tid, "बरसाती", "raincoat", "🧥", "homework", note, hid),
        )
        row = c.execute("SELECT * FROM custom_items WHERE id=?", (cur.lastrowid,)).fetchone()
        core.register_custom(row)
        game("Aarav", "quiz", [("chhatri", 1), ("billi", 1), ("roti", 0)])
        game("Aarav", "trace", [("chhatri", 1), ("ped", 1), ("billi", 1)])
        turn("Aarav", f"c_{cur.lastrowid}", "ask", "बरसाती", "unknown")
        game("Diya", "trace", [("chhatri", 1)])
        from .routes_homework import _snapshot

        hw = c.execute("SELECT * FROM homework WHERE id=?", (hid,)).fetchone()
        c.execute("INSERT INTO homework_submissions (homework_id, child_id, snapshot) VALUES (?,?,?)",
                  (hid, ids["Aarav"], json.dumps(_snapshot(c, hw, ids["Aarav"]))))
        return _info(c, c.execute("SELECT * FROM classes WHERE id=?", (cid,)).fetchone(), tid)
