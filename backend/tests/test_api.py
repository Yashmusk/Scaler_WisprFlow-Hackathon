import json
import os

import pytest

os.environ["WISPR_API_KEY"] = ""  # force mock mode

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
    ],
)
def test_match(item_id, heard, kind):
    assert match(heard, ITEMS[item_id]).kind == kind


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(config, "MOCK_MODE", True)
    from app import db, main
    db.init()
    return TestClient(main.app)


def say(client, **kw):
    r = client.post("/api/turn", json={"child_id": "c1", "item_id": "chhatri", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_dialect_round_to_mastery(client):
    r = say(client, stage="ask", text="छाता")
    assert r["next_stage"] == "explain" and r["home_word"] == "छाता"
    r = say(client, stage="explain", text="बारिश में सर के ऊपर रखते हैं", home_word="छाता")
    assert r["next_stage"] == "practice" and "छतरी" in r["say"]
    r = say(client, stage="practice", text="छतरी", home_word="छाता")
    assert r["next_stage"] is None and r["outcome"] == "mastered"

    d = client.get("/api/dashboard").json()
    row = next(i for i in d["items"] if i["id"] == "chhatri")
    assert row["buckets"]["concept_not_word"] == 1
    assert row["mastered"] == 1
    assert row["dialect_words"] == {"छाता (bhojpuri)": 1}


def test_unknown_word_goes_to_teacher_review(client):
    r = say(client, stage="ask", text="बरसाती")
    assert r["next_stage"] == "ask" and r["tries"] == 1
    r = say(client, stage="ask", text="बरसाती", tries=1)
    assert r["next_stage"] == "practice"

    new = client.get("/api/dashboard").json()["new_words"]
    assert new and new[0]["heard"] == "बरसाती"
    assert client.post(f"/api/new-words/{new[0]['id']}", json={"approve": True, "dialect": "bhojpuri"}).status_code == 200

    # Once approved, the word is recognised as a dialect word.
    r = say(client, stage="ask", text="बरसाती")
    assert r["match"]["kind"] == "dialect"


def test_mock_mode_rejects_audio_only(client):
    r = client.post("/api/turn", json={"child_id": "c1", "item_id": "chhatri", "audio_b64": "AAAA"})
    assert r.status_code == 400
