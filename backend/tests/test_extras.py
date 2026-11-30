import json

from app import core, db
from tests.test_api import client, world  # noqa: F401  (shared fixtures)
from tests.test_review import _clean_custom_words  # noqa: F401  (autouse cleanup of teacher words)


# ---------- classroom mode ----------

def test_roster_lets_children_on_a_shared_phone_tap_their_name(client, world):  # noqa: F811
    client.post("/api/kid/join", json={"name": "Sona", "class_code": world["class"]["code"]})
    r = client.get(f"/api/class-code/{world['class']['code'].lower()}/roster").json()   # case-insensitive
    assert [s["name"] for s in r["students"]] == ["Riya", "Sona"] and r["class"]["language"] == "hi"
    assert set(r["students"][0]) == {"id", "name", "avatar"}                              # nothing else is exposed
    assert client.get("/api/class-code/BOL-NOPE/roster").status_code == 404


# ---------- consent ----------

def test_a_child_needs_a_grown_up_to_say_yes(client, world):  # noqa: F811
    code = world["class"]["code"]
    assert client.post("/api/kid/join", json={"name": "Tiny", "class_code": code, "consent": False}).status_code == 400
    kid = client.post("/api/kid/join", json={"name": "Tiny", "class_code": code, "consent": True}).json()["kid"]
    token = client.get(f"/api/kid/{kid['id']}").json()["guardian_token"]
    assert client.get(f"/api/guardian/{token}").json()["child"]["consent_at"]


# ---------- demo class ----------

def test_demo_class_is_populated_and_idempotent(client):  # noqa: F811
    a = client.post("/api/demo/seed").json()
    b = client.post("/api/demo/seed").json()
    assert a["class_id"] == b["class_id"] and a["code"] == "BOL-DEMO" and len(a["students"]) == 4
    d = client.get(f"/api/class/{a['class_id']}/dashboard", params={"teacher_id": a["teacher_id"]}).json()
    assert d["children"] == 4 and any(i["mastered"] for i in d["items"])
    assert {s["name"] for s in d["insights"]["needs_support"]} >= {"Diya"}                       # struggling pupil
    assert [s["name"] for s in d["insights"]["quiet_achievers"]] == ["Meera"]                     # strong in games, quiet
    assert d["review"] and d["review"][0]["child"] == "Kabir"                                      # AI flag to review
    assert d["new_words"] and d["new_words"][0]["votes"]                                           # family vote on a new word
    hw = client.get(f"/api/class/{a['class_id']}/homework", params={"teacher_id": a["teacher_id"]}).json()[0]
    status = {s["name"]: s["status"] for s in hw["students"]}
    assert status["Aarav"] == "submitted" and status["Diya"] == "in_progress" and hw["to_review"] == 1
    aarav = next(s for s in a["students"] if s["name"] == "Aarav")["id"]
    assert client.post("/api/greet", json={"child_id": aarav, "class_id": a["class_id"]}).status_code == 200  # a demo child can chat
    core.unregister_custom(1)


# ---------- streak and daily goal ----------

def test_streak_and_daily_goal(client, world):  # noqa: F811
    kid, cid = world["kid"], world["cid"]
    assert client.get(f"/api/kid/{kid}/streak").json() == {"streak": 0, "talked": False, "played": False, "goal_met": False}
    client.post("/api/chat/turn", json={"child_id": kid, "class_id": cid, "item_id": "chhatri", "text": "haan", "step": 0})
    s = client.get(f"/api/kid/{kid}/streak").json()
    assert s["streak"] == 1 and s["talked"] and not s["played"] and not s["goal_met"]
    client.post("/api/games/finish", json={"child_id": kid, "class_id": cid, "game": "quiz", "results": [{"item_id": "chhatri", "correct": True}]})
    assert client.get(f"/api/kid/{kid}/streak").json()["goal_met"] is True
    with db.connect() as c:                                    # pretend the same activity also happened yesterday and the day before
        for back in (1, 2):
            c.execute("INSERT INTO game_results (child_id, game, item_id, correct, points, created_at) VALUES (?,?,?,?,?, datetime('now', ?))",
                      (kid, "quiz", "billi", 1, 10, f"-{back} day"))
    assert client.get(f"/api/kid/{kid}/streak").json()["streak"] == 3


# ---------- parents' weekly report ----------

def test_weekly_report_for_parents(client, world):  # noqa: F811
    kid, cid = world["kid"], world["cid"]
    for text, step, hw in (("छाता", 1, None), ("छतरी", 2, "छाता")):
        client.post("/api/chat/turn", json={"child_id": kid, "class_id": cid, "item_id": "chhatri", "text": text, "step": step, "home_word": hw})
    client.post("/api/games/finish", json={"child_id": kid, "class_id": cid, "game": "quiz",
                                           "results": [{"item_id": "chhatri", "correct": True}, {"item_id": "billi", "correct": False}]})
    token = client.get(f"/api/kid/{kid}").json()["guardian_token"]
    r = client.get(f"/api/guardian/{token}/weekly").json()
    s = r["stats"]
    assert s["games"] == 2 and s["accuracy"] == 50 and s["mastered"] == ["छतरी"] and s["days_active"] == 1 and s["points"] >= 25
    assert "Riya" in r["text_hi"] and "छतरी" in r["text_hi"] and "50%" in r["text_en"]
    assert client.get("/api/guardian/nope/weekly").status_code == 404


# ---------- teacher CSV ----------

def test_class_report_csv(client, world):  # noqa: F811
    client.post("/api/games/finish", json={"child_id": world["kid"], "class_id": world["cid"], "game": "quiz",
                                           "results": [{"item_id": "chhatri", "correct": True}]})
    r = client.get(f"/api/class/{world['cid']}/report.csv", params={"teacher_id": world["tid"]})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"] and world["class"]["code"] in r.headers["content-disposition"]
    text = r.content.decode("utf-8-sig")                       # opens cleanly in Excel (BOM)
    header, row = text.strip().splitlines()[:2]
    assert header.startswith("Student,Home language,Class language") and row.startswith("Riya,Hindi,Hindi")
    other = client.post("/api/teacher/login", json={"name": "Raj", "email": "raj@x.in"}).json()["teacher_id"]
    assert client.get(f"/api/class/{world['cid']}/report.csv", params={"teacher_id": other}).status_code == 404


# ---------- revision loop ----------

def test_old_words_come_back_for_revision(client, world):  # noqa: F811
    kid, cid = world["kid"], world["cid"]
    client.post("/api/greet", json={"child_id": kid, "class_id": cid})
    for text, step, hw in (("छाता", 1, None), ("छतरी", 2, "छाता")):
        client.post("/api/chat/turn", json={"child_id": kid, "class_id": cid, "item_id": "chhatri", "text": text, "step": step, "home_word": hw})
    assert client.post("/api/greet", json={"child_id": kid, "class_id": cid}).json()["item_id"] != "chhatri"   # fresh win: move on
    with db.connect() as c:
        c.execute("UPDATE turns SET created_at=datetime('now','-3 day') WHERE child_id=?", (kid,))
    again = client.post("/api/greet", json={"child_id": kid, "class_id": cid}).json()["item_id"]
    assert again == "chhatri"                                                                                  # 3 days later: revise it
    opener = client.post("/api/chat/start", json={"child_id": kid, "class_id": cid, "item_id": "chhatri"}).json()["say"]
    assert "याद" in opener                                                                                    # "remember? you taught me this"
    assert json.dumps(opener)
