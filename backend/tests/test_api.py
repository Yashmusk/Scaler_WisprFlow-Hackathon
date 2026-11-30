import json
import os

import pytest

for _k in ("GEMINI_API_KEY", "GROQ_API_KEY", "WISPR_API_KEY"):
    os.environ[_k] = ""  # force mock mode: the app must work with no keys

from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.matcher import match  # noqa: E402

ITEMS = {
    it["id"]: it
    for ch in json.loads(config.CURRICULUM_PATH.read_text(encoding="utf-8"))["chapters"]
    for it in ch["items"]
}


@pytest.mark.parametrize(
    "item_id,heard,kind",
    [
        ("chhatri", "छाता", "dialect"),
        ("chhatri", "chhata", "dialect"),
        ("chhatri", "ये छाता है", "dialect"),
        ("chhatri", "छतरी", "textbook"),
        ("chhatri", "chhatri", "textbook"),   # sounds like Marwari छत्री too, must count as textbook
        ("chhatri", "kela", "unknown"),
        ("ladka", "larka", "textbook"),
        ("ladka", "chhora", "dialect"),
        ("mendhak", "beng", "dialect"),
        ("billi", "minki", "dialect"),
        ("subah", "सुबह", "textbook"),
        ("roti", "सोहारी", "dialect"),
        ("ped", "गाछ", "dialect"),
        ("zyada", "बेसी", "dialect"),
    ],
)
def test_match_hindi_belt(item_id, heard, kind):
    assert match(heard, ITEMS[item_id]).kind == kind


def _view(item_id, lang):
    from app import core, languages
    return core.view(core.ITEMS[item_id], languages.get(lang))


@pytest.mark.parametrize(
    "lang,item_id,heard,kind",
    [
        ("gu", "chhatri", "છત્રી", "textbook"),
        ("gu", "ped", "ઝાડ", "dialect"),
        ("bn", "chhatri", "ছাতা", "textbook"),
        ("bn", "paani", "পানি", "dialect"),
        ("ta", "chhatri", "குடை", "textbook"),
        ("te", "paani", "నీళ్ళు", "dialect"),
        ("mr", "billi", "मांजर", "textbook"),
        ("en", "chhatri", "umbrella", "textbook"),
        ("gu", "chhatri", "kela", "unknown"),
    ],
)
def test_match_other_languages(lang, item_id, heard, kind):
    assert match(heard, _view(item_id, lang)).kind == kind


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(config, "MOCK_MODE", True)
    monkeypatch.setattr(config, "HAS_LLM", False)
    from app import db, main
    db.init()
    return TestClient(main.app)


@pytest.fixture
def world(client):
    """A teacher with an EVS class and one child enrolled."""
    t = client.post("/api/teacher/login", json={"name": "Meena", "email": "m@school.in"}).json()
    cl = client.post(f"/api/teacher/{t['teacher_id']}/classes", json={"name": "Class 3A", "subject": "evs"}).json()
    j = client.post("/api/kid/join", json={"name": "Riya", "class_code": cl["code"], "language": "hi"}).json()
    return {"tid": t["teacher_id"], "class": cl, "kid": j["kid"]["id"], "cid": j["class_id"]}


def say(client, w, **kw):
    body = {"child_id": w["kid"], "class_id": w["cid"], "item_id": "chhatri", **kw}
    r = client.post("/api/turn", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_starts_without_keys(client):
    h = client.get("/api/health").json()
    assert h["ok"] and h["mock_mode"]
    langs = {l["code"] for l in client.get("/api/languages").json()}
    assert {"hi", "gu", "bn", "bho", "mai", "mwr", "ta", "te"} <= langs


def test_join_with_wrong_code_fails(client):
    r = client.post("/api/kid/join", json={"name": "A", "class_code": "BOL-0000"})
    assert r.status_code == 404


def test_teacher_only_sees_own_class(client, world):
    other = client.post("/api/teacher/login", json={"name": "Raj", "email": "raj@school.in"}).json()
    r = client.get(f"/api/class/{world['class']['id']}/dashboard", params={"teacher_id": other["teacher_id"]})
    assert r.status_code == 404


def test_dialect_round_to_mastery(client, world):
    r = say(client, world, stage="ask", text="छाता")
    assert r["next_stage"] == "explain" and r["home_word"] == "छाता"
    r = say(client, world, stage="explain", text="बारिश में सर के ऊपर रखते हैं", home_word="छाता")
    assert r["next_stage"] == "practice" and "छतरी" in r["say"]
    r = say(client, world, stage="practice", text="छतरी", home_word="छाता")
    assert r["next_stage"] is None and r["outcome"] == "mastered"

    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    row = next(i for i in d["items"] if i["id"] == "chhatri")
    assert row["buckets"]["concept_not_word"] == 1 and row["mastered"] == 1
    assert row["dialect_words"] == {"छाता (bhojpuri)": 1}
    stu = d["students"][0]
    assert stu["name"] == "Riya" and stu["mastered"] == 1


def test_unknown_word_goes_to_teacher_review(client, world):
    r = say(client, world, stage="ask", text="बरसाती")
    assert r["next_stage"] == "ask" and r["tries"] == 1
    r = say(client, world, stage="ask", text="बरसाती", tries=1)
    assert r["next_stage"] == "practice"

    new = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()["new_words"]
    assert new and new[0]["heard"] == "बरसाती"
    assert client.post(f"/api/new-words/{new[0]['id']}", json={"approve": True, "dialect": "bhojpuri"}).status_code == 200
    assert say(client, world, stage="ask", text="बरसाती")["match"]["kind"] == "dialect"


def test_gujarati_class_teaches_gujarati_words(client, world):
    # The class language is set by the teacher; Chintu then teaches that language's words.
    cl = client.post(f"/api/teacher/{world['tid']}/classes", json={"name": "3-G", "subject": "evs", "language": "gu"}).json()
    j = client.post("/api/kid/join", json={"name": "Mehul", "class_code": cl["code"], "language": "gu"}).json()
    r = client.post("/api/turn", json={"child_id": j["kid"]["id"], "class_id": cl["id"], "item_id": "chhatri", "stage": "ask", "text": "છત્રી"})
    assert r.status_code == 200
    r = r.json()
    assert r["match"]["kind"] == "textbook" and "છત્રી" in r["say"]


def test_memory_and_proactive_greeting(client, world):
    g = client.post("/api/greet", json={"child_id": world["kid"], "class_id": world["cid"]}).json()
    assert "Riya" in g["say"] or "रिया" in g["say"] or g["say"]
    assert g["item_id"]
    say(client, world, stage="ask", text="छाता")
    say(client, world, stage="explain", text="सर के ऊपर", home_word="छाता")
    say(client, world, stage="practice", text="छतरी", home_word="छाता")
    # Next session: Chintu remembers the word the child taught him and speaks first.
    g2 = client.post("/api/greet", json={"child_id": world["kid"], "class_id": world["cid"]}).json()
    assert "छाता" in g2["say"]
    assert g2["item_id"] != "chhatri"   # moves on to something new
    diary = client.get(f"/api/kid/{world['kid']}/diary").json()
    assert any(s["word"] == "छाता" for s in diary["stamps"])


def test_elder_call_updates_diary_and_teacher(client, world):
    kid = client.post(f"/api/kid/{world['kid']}/elders", json={"name": "Dadi", "relation": "Dadi", "language": "hi"}).json()
    eid = kid["elders"][0]["id"]
    s = client.post("/api/guru/start", json={"child_id": world["kid"], "elder_id": eid, "class_id": world["cid"]}).json()
    assert s["queue"] and "Dadi" in s["say"]
    body = {"child_id": world["kid"], "elder_id": eid, "class_id": world["cid"], "queue": s["queue"], "step": 0, "text": "बरसाती"}
    t = client.post("/api/guru/turn", json=body).json()
    assert t["tries"] == 1 and t["step"] == 0 and "पक्का" in t["say"]   # asked "are you sure?" first
    t = client.post("/api/guru/turn", json={**body, "tries": 1}).json()
    assert t["match"]["kind"] == "unknown" and not t["done"] and t["step"] == 1
    stamps = client.get(f"/api/kid/{world['kid']}/diary").json()["stamps"]
    assert any(x["kind"] == "elder" and x["who"] == "Dadi" for x in stamps)
    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert any(w["source"] == "elder" for w in d["new_words"])


def test_mock_mode_rejects_audio_only(client, world):
    r = client.post("/api/turn", json={"child_id": world["kid"], "item_id": "chhatri", "audio_b64": "AAAA"})
    assert r.status_code == 400


def test_subject_filter(client, world):
    items = client.get("/api/items", params={"child_id": world["kid"], "class_id": world["cid"]}).json()["items"]
    ids = {i["id"] for i in items}
    assert {"chhatri", "ladka", "subah", "mendhak", "billi", "roti", "gaay", "nadi"} <= ids   # EVS words only
    assert "chand" not in ids and "aadha" not in ids                                           # science / maths excluded


def test_signup_without_class_code(client):
    j = client.post("/api/kid/join", json={"name": "Solo", "language": "gu"}).json()
    assert j["class_id"] is None and j["kid"]["classes"] == []
    kid = j["kid"]["id"]
    items = client.get("/api/items", params={"child_id": kid}).json()["items"]
    from app import core
    assert len(items) == len([i for i in core.ITEMS.values() if not i.get("custom")]) >= 40   # no class = all subjects
    g = client.post("/api/greet", json={"child_id": kid}).json()
    assert g["say"] and g["item_id"]
    r = client.post("/api/turn", json={"child_id": kid, "item_id": "chhatri", "text": "છત્રી"})
    assert r.status_code == 200 and r.json()["match"]["kind"] == "textbook"
    # a wrong code is still rejected, and joining later works
    assert client.post("/api/kid/join", json={"name": "Solo", "class_code": "BOL-0000"}).status_code == 404


@pytest.mark.parametrize(
    "item_id,heard,kind",
    [("chhatri", "chaata", "dialect"), ("ladka", "laika", "dialect"), ("ped", "ped", "textbook"), ("ped", "gach", "dialect"),
     ("zyada", "besi", "dialect"), ("roti", "sohari", "dialect"), ("chhatri", "ye chhata hai", "dialect")],
)
def test_hinglish_typed_answers(item_id, heard, kind):
    from app import core, languages
    assert match(heard, core.view(core.ITEMS[item_id], languages.get("bho"))).kind == kind
