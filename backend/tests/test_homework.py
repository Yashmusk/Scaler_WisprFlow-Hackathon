from app import style
from tests.test_api import client, world  # noqa: F401  (shared fixtures)
from tests.test_review import _clean_custom_words  # noqa: F401  (autouse cleanup)


def chat(client, w, text, item="chhatri", **kw):  # noqa: F811
    r = client.post("/api/chat/turn", json={"child_id": w["kid"], "class_id": w["cid"], "item_id": item, "text": text, **kw})
    assert r.status_code == 200, r.text
    return r.json()


# ---------- script mirroring ----------

def test_classify_and_romanize():
    assert style.classify("ye chhata hai") == "r" and style.classify("ये छाता है") == "n" and style.classify("😀") is None
    assert style.romanize("छतरी") == "chhatri"
    assert style.romanize("તારા ઘરે તેને શું કહે છે?") == "taaraa ghare tene shun kahe chhe?"
    assert style.romanize("वाह! ⭐ 123 ok") == "vaah! ⭐ 123 ok"          # emoji, digits and English are untouched


def test_chintu_switches_script_after_five_of_six_and_back(client, world):  # noqa: F811
    kid = world["kid"]
    r = chat(client, world, "haan hai", typed=True, step=0)
    assert any("ऀ" <= ch <= "ॿ" for ch in r["say"]) and r["script"] == "native"   # starts in the native script
    for _ in range(3):                                                                         # 4 Hinglish messages so far: not yet
        chat(client, world, "mere ghar mein hai", typed=True, step=0)
    assert style.current(kid) == "native"
    r = chat(client, world, "mere ghar mein hai", typed=True, step=0)                          # the 5th
    assert r["script"] == "roman"
    assert not any("ऀ" <= ch <= "ॿ" for ch in r["say"])                              # now typed in Roman letters
    assert any("ऀ" <= ch <= "ॿ" for ch in r["spoken"])                               # but spoken from the native text
    for _ in range(4):                                                                         # 4 native messages: stays Roman
        r = chat(client, world, "हाँ हमारे घर में है", typed=True, step=0)
    assert r["script"] == "roman"
    r = chat(client, world, "हाँ हमारे घर में है", typed=True, step=0)                          # the 5th native one: back
    assert r["script"] == "native" and any("ऀ" <= ch <= "ॿ" for ch in r["say"])


def test_voice_does_not_change_the_script(client, world):  # noqa: F811
    for _ in range(8):
        chat(client, world, "mere ghar mein hai", typed=False, step=0)     # not typed (spoken or tapped)
    assert style.current(world["kid"]) == "native"


def test_home_boli_stays_gujarati_only_the_script_changes(client, world):  # noqa: F811
    cl = client.post(f"/api/teacher/{world['tid']}/classes", json={"name": "3-H", "subject": "evs", "language": "hi"}).json()
    j = client.post("/api/kid/join", json={"name": "Mehul", "class_code": cl["code"], "language": "gu"}).json()
    kid = j["kid"]["id"]
    for _ in range(5):
        client.post("/api/chat/turn", json={"child_id": kid, "class_id": cl["id"], "item_id": "chhatri", "text": "tame su kaho cho", "typed": True, "step": 0})
    s = client.post("/api/chat/start", json={"child_id": kid, "class_id": cl["id"], "item_id": "chhatri"}).json()
    assert "઀" > max(s["say"]) or not any("઀" <= ch <= "૿" for ch in s["say"])   # Gujarati letters now shown in Roman
    assert client.get(f"/api/kid/{kid}").json()["language"] == "gu"                              # the home language did not change


# ---------- homework ----------

def make_hw(client, w, **kw):  # noqa: F811
    body = {"teacher_id": w["tid"], "title": "बारिश का दिन", "note": "Talk about wearing it in the rain", "games": ["quiz"],
            "keywords": ["बरसाती"], "due": "2026-12-05", **kw}
    r = client.post(f"/api/class/{w['cid']}/homework", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_homework_end_to_end(client, world):  # noqa: F811
    hid = make_hw(client, world)
    kid = world["kid"]
    hw = client.get(f"/api/kid/{kid}/homework").json()[0]
    assert hw["status"] == "not_started" and hw["games"] == [{"id": "quiz", "done": False}] and hw["words"][0]["word"] == "बरसाती"
    assert client.post(f"/api/homework/{hid}/submit", json={"child_id": kid}).status_code == 400   # not finished yet

    # do the tasks: play the assigned game and talk to Chintu about the keyword
    client.post("/api/games/finish", json={"child_id": kid, "class_id": world["cid"], "game": "quiz",
                                           "results": [{"item_id": "chhatri", "correct": True}, {"item_id": "billi", "correct": False}]})
    word_id = hw["words"][0]["item_id"]
    chat(client, world, "baarish mein pehente hain", item=word_id, step=0)
    hw = client.get(f"/api/kid/{kid}/homework").json()[0]
    assert hw["ready"] and hw["status"] == "ready"
    assert client.post(f"/api/homework/{hid}/submit", json={"child_id": kid}).json()["already"] is False
    assert client.post(f"/api/homework/{hid}/submit", json={"child_id": kid}).json()["already"] is True   # no double submit

    # teacher sees it, reviews it
    t = client.get(f"/api/class/{world['cid']}/homework", params={"teacher_id": world["tid"]}).json()[0]
    s = t["students"][0]
    assert t["submitted"] == 1 and t["to_review"] == 1 and s["submission"]["snapshot"]["games"]["quiz"] == {"answers": 2, "correct": 1}
    assert s["submission"]["snapshot"]["words"][0]["word"] == "बरसाती"
    assert client.get(f"/api/kid/{kid}/feedback").json() == []                                  # nothing to show yet
    r = client.post(f"/api/homework/submissions/{s['submission']['id']}/review", json={"teacher_id": world["tid"], "stars": 4, "note": "Shabash! Great job"})
    assert r.status_code == 200

    # ... and the student gets a popup once
    fb = client.get(f"/api/kid/{kid}/feedback").json()
    assert fb[0]["stars"] == 4 and fb[0]["teacher_note"] == "Shabash! Great job" and fb[0]["title"] == "बारिश का दिन"
    client.post(f"/api/kid/{kid}/feedback/{fb[0]['id']}/seen")
    assert client.get(f"/api/kid/{kid}/feedback").json() == []
    assert client.get(f"/api/kid/{kid}/homework").json()[0]["submission"]["stars"] == 4


def test_homework_for_one_student_and_cleanup(client, world):  # noqa: F811
    other = client.post("/api/kid/join", json={"name": "Sona", "class_code": world["class"]["code"]}).json()["kid"]["id"]
    hid = make_hw(client, world, child_id=other)
    assert client.get(f"/api/kid/{world['kid']}/homework").json() == []
    assert client.get(f"/api/kid/{other}/homework").json()[0]["id"] == hid
    assert client.get(f"/api/class/{world['cid']}/custom-words", params={"teacher_id": world["tid"]}).json() == []   # not in the loose-words list
    assert client.delete(f"/api/class/{world['cid']}/homework/{hid}", params={"teacher_id": world["tid"]}).status_code == 200
    assert client.get(f"/api/kid/{other}/homework").json() == []
    items = client.get("/api/items", params={"child_id": other, "class_id": world["cid"]}).json()["items"]
    assert not any(i["custom"] for i in items)


def test_homework_validation_and_ownership(client, world):  # noqa: F811
    base = {"teacher_id": world["tid"], "title": "x", "games": ["quiz"]}
    url = f"/api/class/{world['cid']}/homework"
    assert client.post(url, json={**base, "games": ["nope"]}).status_code == 400
    assert client.post(url, json={**base, "due": "5 Dec"}).status_code == 400
    assert client.post(url, json={"teacher_id": world["tid"], "title": "x"}).status_code == 400         # nothing to do
    assert client.post(url, json={**base, "note": "tu chutiya hai"}).status_code == 400
    other = client.post("/api/teacher/login", json={"name": "Raj", "email": "raj@x.in"}).json()["teacher_id"]
    assert client.post(url, json={**base, "teacher_id": other}).status_code == 404
    hid = make_hw(client, world)
    sid_fake = 999
    assert client.post(f"/api/homework/submissions/{sid_fake}/review", json={"teacher_id": world["tid"], "stars": 5}).status_code == 404
    assert client.post(f"/api/homework/submissions/1/review", json={"teacher_id": world["tid"], "stars": 9}).status_code == 422
    assert hid


def test_homework_words_come_first_and_status_is_reported(client, world):  # noqa: F811
    from app import core, memory
    items = core.items_for(None, world["cid"], world["kid"])
    ordered, status = memory.priority_order(world["kid"], items)
    assert [status[i["id"]] for i in ordered] == sorted((status[i["id"]] for i in ordered), key=["homework", "stumbled", "new", "mastered"].index)
    assert set(status.values()) <= {"homework", "stumbled", "new", "mastered"}
    r = client.get(f"/api/items?child_id={world['kid']}&class_id={world['cid']}").json()
    assert all("status" in i for i in r["items"])


def test_concept_homework_replaces_cards_until_done(client, world):  # noqa: F811
    r = client.post(f"/api/class/{world['cid']}/homework", json={
        "teacher_id": world["tid"], "title": "Transpiration", "note": "Plants lose water through leaves", "kind": "concept", "games": ["trace"]})
    assert r.status_code == 200, r.text
    items = client.get(f"/api/items?child_id={world['kid']}&class_id={world['cid']}").json()
    assert items["homework_only"] and len(items["items"]) == 1                      # no umbrella cards, only the concept
    it = items["items"][0]
    assert it["kind"] == "concept" and it["textbook"] == "Transpiration" and it["homework"]["games"] == ["trace"]
    s = client.post("/api/chat/start", json={"child_id": world["kid"], "class_id": world["cid"], "item_id": it["id"]}).json()
    assert "Transpiration" in s["say"] or "ट्रांसपिरेशन" in s["say"] or "Transpiration" in s["spoken"]
    t = chat(client, world, "ok", item=it["id"], typed=True, step=0)               # no LLM in tests: explains from the teacher's note and finishes
    assert t["done"] and "trace" in t["say"].lower() or "Trace" in t["say"]
    after = client.get(f"/api/items?child_id={world['kid']}&class_id={world['cid']}").json()
    assert not after["homework_only"] and len(after["items"]) > 1                   # homework done: normal cards are back


def test_concept_comes_before_keyword_cards(client, world):  # noqa: F811
    base = {"teacher_id": world["tid"], "games": ["quiz"]}
    client.post(f"/api/class/{world['cid']}/homework", json={**base, "title": "Rain words", "keywords": ["barsati"]})
    client.post(f"/api/class/{world['cid']}/homework", json={**base, "title": "Respiration", "kind": "concept", "note": "We breathe in air"})
    items = client.get(f"/api/items?child_id={world['kid']}&class_id={world['cid']}").json()["items"]
    assert items[0]["kind"] == "concept"
    g = client.post("/api/greet", json={"child_id": world["kid"], "class_id": world["cid"]}).json()
    assert g["item_id"] == items[0]["id"]
