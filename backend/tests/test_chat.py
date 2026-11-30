import pytest

from app import safety
from tests.test_api import client, world  # noqa: F401  (shared fixtures)


@pytest.mark.parametrize("text,cat", [
    ("मैं मरना चाहता हूँ", "self_harm"),
    ("mujhe mar jana hai", "self_harm"),
    ("i want to die", "self_harm"),
    ("I wanna kill myself", "self_harm"),
    ("मुझे जीना नहीं है", "self_harm"),
    ("মরে যেতে চাই", "self_harm"),
    ("મરી જવું છે", "self_harm"),
    ("mujhe maarte hain ghar mein", "abuse_risk"),
    ("someone touches me", "abuse_risk"),
    ("tu chutiya hai", "inappropriate"),
    ("छाता", None),
    ("meri billi mar gayi", None),            # grief about a pet is not self-harm
    ("मेरा कुत्ता मर गया", None),
    ("barish mein chhata lagate hain", None),
])
def test_classify(text, cat):
    assert safety.classify(text) == cat


def test_sanitize_and_reply_filter():
    assert safety.sanitize_fact("has a cat named Moti") == "has a cat named Moti"
    assert safety.sanitize_fact("my number is 9876543210") is None
    assert safety.sanitize_fact("mail me a@b.com") is None
    assert not safety.reply_is_safe("you should kill yourself")
    assert safety.reply_is_safe("वाह, बहुत मज़ा आया!")


def start(client, w, item="chhatri"):  # noqa: F811
    r = client.post("/api/chat/start", json={"child_id": w["kid"], "class_id": w["cid"], "item_id": item})
    assert r.status_code == 200, r.text
    return r.json()


def talk(client, w, text, **kw):  # noqa: F811
    r = client.post("/api/chat/turn", json={"child_id": w["kid"], "class_id": w["cid"], "item_id": "chhatri", "text": text, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_scripted_chat_learns_both_words(client, world):  # noqa: F811
    client.post("/api/greet", json={"child_id": world["kid"], "class_id": world["cid"]})   # first visit
    assert "☂️" in start(client, world)["say"]
    r = talk(client, world, "haan hai", step=0)
    assert r["step"] == 1 and not r["done"] and "क्या कहते" in r["say"]        # natural chat, not "what is this?"
    r = talk(client, world, "छाता", step=1)
    assert r["step"] == 2 and r["home_word"] == "छाता" and r["learned"][0]["school"] == "छतरी"
    r = talk(client, world, "बारिश में सर पर लगाते हैं", step=2, home_word="छाता")
    assert r["done"] and "छतरी" in r["say"] and "छाता" in r["say"]

    # memory: next call continues from here
    g = client.post("/api/greet", json={"child_id": world["kid"], "class_id": world["cid"]}).json()
    assert "छाता" in g["say"]
    mem = client.get(f"/api/kid/{world['kid']}/memory").json()
    assert any("छाता" in h for h in mem["home_words"])


def test_unknown_home_word_is_double_checked_then_sent_to_family(client, world):  # noqa: F811
    r = talk(client, world, "बरसाती", step=1)
    assert r["step"] == 1 and r["tries"] == 1 and "पक्का" in r["say"]
    assert client.get(f"/api/kid/{world['kid']}/checks").json() == []
    r = talk(client, world, "बरसाती", step=1, tries=1)
    assert r["step"] == 2
    assert client.get(f"/api/kid/{world['kid']}/checks").json()[0]["heard"] == "बरसाती"


def test_self_harm_alerts_parents_in_their_language(client, world):  # noqa: F811
    client.post(f"/api/kid/{world['kid']}/elders", json={"name": "Mummy", "relation": "Mummy", "phone": "9876543210", "language": "gu"})
    client.post(f"/api/kid/{world['kid']}/elders", json={"name": "Dadi", "relation": "Dadi", "language": "hi"})
    r = talk(client, world, "मैं मरना चाहता हूँ", step=1)
    assert r["done"] and "1098" in r["say"]                                   # fixed caring line, no improvisation
    s = r["safety"]
    assert s["category"] == "self_harm" and len(s["family"]) == 2
    by = {f["name"]: f["text"] for f in s["family"]}
    assert "મરવું" not in by["Mummy"] and "ચિંતાજનક" in by["Mummy"] and "Riya" in by["Mummy"]   # Gujarati
    assert "चिंता" in by["Dadi"] and "मैं मरना चाहता हूँ" in by["Dadi"]        # Hindi, with the child's own words
    # parent page + teacher both see it
    g = client.get(f"/api/guardian/{s['guardian_token']}").json()
    assert g["alerts"][0]["category"] == "self_harm" and "मरना" in g["alerts"][0]["quote"]
    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert d["safety"][0]["child"] == "Riya"


def test_alert_without_saved_family_still_gives_a_message(client, world):  # noqa: F811
    r = talk(client, world, "i want to die", step=0)
    assert r["safety"]["family"][0]["text"] and r["safety"]["helplines"]


def test_bad_words_get_a_gentle_redirect_not_an_alert(client, world):  # noqa: F811
    r = talk(client, world, "tu chutiya hai", step=1)
    assert r["done"] is False and r["heard"] == "…" and "safety" not in r
    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert d["safety"] == []                                                  # logged for parents, not a teacher alarm


def test_parent_controls_pause_and_daily_limit(client, world):  # noqa: F811
    token = client.get(f"/api/kid/{world['kid']}").json()["guardian_token"]
    assert token
    talk(client, world, "haan", step=0)
    assert client.put(f"/api/guardian/{token}/settings", json={"chat_enabled": False, "daily_limit": 40}).status_code == 200
    r = talk(client, world, "haan", step=0)
    assert r["blocked"] and "आराम" in r["say"]
    assert client.post("/api/greet", json={"child_id": world["kid"]}).json()["blocked"]
    client.put(f"/api/guardian/{token}/settings", json={"chat_enabled": True, "daily_limit": 1})
    assert talk(client, world, "haan", step=0)["blocked"]                     # 1 turn already used today
    g = client.get(f"/api/guardian/{token}").json()
    assert g["usage_today"] >= 1 and g["settings"]["daily_limit"] == 1
    assert client.get("/api/guardian/nope").status_code == 404


def test_llm_helper_checks():
    from app import chat as chatmod
    assert chatmod.uncertain("इसको क्या कोट बोलते हैं या टीशर्ट") and chatmod.uncertain("shayad chhata?") and chatmod.uncertain("पता नहीं")
    assert not chatmod.uncertain("hum ise chhata kahte hain")
    assert chatmod.grounded("छाता", "hum ise chhata kahte hain") and not chatmod.grounded("कोट", "hum ise chhata kahte hain")


def test_llm_cannot_invent_home_words_and_must_share_the_school_word(client, world, monkeypatch):  # noqa: F811
    from app import chat as chatmod
    from app import config
    monkeypatch.setattr(config, "HAS_LLM", True)

    async def fake(*a, **k):   # a careless model: invents a "home word" from a question and says goodbye far too early
        return {"reply": "बहुत बढ़िया!", "home_words": ["कोट"], "facts": [], "concerns": [], "topic_done": True}

    monkeypatch.setattr(chatmod, "converse", fake)
    r = talk(client, world, "इसको क्या कोट बोलते हैं या टीशर्ट", step=1)
    assert r["learned"] == [] and r["done"] is False                 # the invented word is dropped; too early to finish
    r = talk(client, world, "बारिश में पहनते हैं", step=2)
    assert "छतरी" in r["say"]                                        # the school word is always shared by turn 2
    r = talk(client, world, "अच्छा", step=3)
    assert r["done"] and "छतरी" in r["say"]                          # a fixed wrap-up: it never drags on
    assert client.get(f"/api/kid/{world['kid']}/checks").json() == []   # nothing wrong was queued for the teacher or family


def test_llm_home_word_the_child_really_said_is_kept(client, world, monkeypatch):  # noqa: F811
    from app import chat as chatmod
    from app import config
    monkeypatch.setattr(config, "HAS_LLM", True)

    async def fake(*a, **k):
        return {"reply": "वाह!", "home_words": ["छाता"], "facts": [], "concerns": [], "topic_done": False}

    monkeypatch.setattr(chatmod, "converse", fake)
    r = talk(client, world, "hum ise chhata kahte hain", step=1)
    assert [x["home"] for x in r["learned"]] == ["छाता"]


@pytest.mark.parametrize("text,expected", [
    ("No, I don't have.", True), ("nhi ptaa", True), ("Hi, Pata.", True), ("pata nahi", True), ("नहीं", True),
    ("hum ise chhata kahte hain", False), ("barish mein sar pe lagate hain", False),
])
def test_denial(text, expected):
    from app import chat
    assert chat.denial(text) is expected


def test_not_words_are_never_learned():
    from app import chat
    assert not chat.is_real_word("Pata") and not chat.is_real_word("nahi pata") and chat.is_real_word("chhata")


def test_no_answer_moves_on_instead_of_repeating(client, world):  # noqa: F811
    # no LLM in tests: the scripted chat must also move on after "I don't have it" and never save it as a word
    start = client.post("/api/chat/start", json={"child_id": world["kid"], "item_id": "chhatri"}).json()
    r = client.post("/api/chat/turn", json={"child_id": world["kid"], "item_id": "chhatri", "step": 0, "tries": 0, "home_word": None, "text": "No, I don't have.", "typed": True}).json()
    assert r["step"] == 2 and r["learned"] == [] and r["say"] != start["say"]
    r2 = client.post("/api/chat/turn", json={"child_id": world["kid"], "item_id": "chhatri", "step": 1, "tries": 0, "home_word": None, "text": "nhi ptaa", "typed": True}).json()
    assert r2["step"] == 2 and r2["learned"] == []
