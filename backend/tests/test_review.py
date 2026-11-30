import pytest

from app import core
from tests.test_api import client, world  # noqa: F401  (shared fixtures)


@pytest.fixture(autouse=True)
def _clean_custom_words():
    yield
    for k in [k for k, v in core.ITEMS.items() if v.get("custom")]:
        core.ITEMS.pop(k)


def new_class(client, w, **kw):  # noqa: F811
    body = {"name": "X", "subject": "evs", **kw}
    return client.post(f"/api/teacher/{w['tid']}/classes", json=body).json()


def join(client, code, name="Mehul", language="bho"):  # noqa: F811
    return client.post("/api/kid/join", json={"name": name, "class_code": code, "language": language}).json()


def chat(client, kid, cid, text, item="chhatri", **kw):  # noqa: F811
    r = client.post("/api/chat/turn", json={"child_id": kid, "class_id": cid, "item_id": item, "text": text, **kw})
    assert r.status_code == 200, r.text
    return r.json()


# ---------- two languages: home boli + the language the teacher set for the class ----------

def test_teacher_sets_class_language_and_chintu_teaches_it(client, world):  # noqa: F811
    cl = new_class(client, world, language="gu")
    assert cl["language"] == "gu"
    j = join(client, cl["code"], language="bho")                       # Bhojpuri at home, Gujarati in class
    kid, cid = j["kid"]["id"], j["class_id"]
    assert j["kid"]["language"] == "bho" and j["kid"]["classes"][0]["language"] == "gu"
    items = client.get("/api/items", params={"child_id": kid, "class_id": cid}).json()
    umbrella = next(i for i in items["items"] if i["id"] == "chhatri")
    assert umbrella["textbook"] == "છત્રી"                               # the school word is in the CLASS language
    assert items["lang"]["tts"] == "hi-IN"                              # Chintu speaks the home boli (Bhojpuri ~ Hindi voice)
    assert umbrella["home_example"] == "छाता"                           # and the Bhojpuri home word is still recognised
    r = chat(client, kid, cid, "छाता", step=1)
    assert r["match"]["kind"] == "dialect"
    r = chat(client, kid, cid, "છત્રી", step=2)
    assert r["match"]["kind"] == "textbook"


def test_class_language_defaults_to_hindi(client, world):  # noqa: F811
    assert world["class"]["language"] == "hi"
    k = client.get(f"/api/kid/{world['kid']}").json()
    assert k["classes"][0]["language"] == "hi"


# ---------- AI flags things for the teacher ----------

def test_wrong_thing_is_flagged_for_teacher_not_learned(client, world):  # noqa: F811
    kid, cid = world["kid"], world["cid"]
    chat(client, kid, cid, "billi", step=1)                             # "what do you call it at home?" -> "cat"
    r = chat(client, kid, cid, "billi", step=1, tries=1)               # sure? -> still "cat"
    assert r["learned"] == []                                           # NOT stored as a home word for the umbrella
    d = client.get(f"/api/class/{cid}/dashboard", params={"teacher_id": world["tid"]}).json()
    f = d["review"][0]
    assert f["kind"] == "confusion" and f["said"] == "billi" and "cat" in f["note"] and f["word"] == "छतरी"
    assert d["new_words"] == []                                         # not mixed into "new home words"
    stu = d["students"][0]
    assert stu["flags"][0]["said"] == "billi"                           # also on that student's card

    # teacher confirms it is a real mix-up -> Chintu will teach the word again, and it shows as "stuck"
    assert client.post(f"/api/flags/{f['id']}", json={"teacher_id": world["tid"], "action": "wrong"}).status_code == 200
    d = client.get(f"/api/class/{cid}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert d["review"] == [] and "छतरी" in d["students"][0]["stuck_on"]
    g = client.post("/api/greet", json={"child_id": kid, "class_id": cid}).json()
    assert g["item_id"] == "chhatri"                                    # Chintu revisits the mixed-up word first


def test_teacher_can_accept_a_flagged_word(client, world):  # noqa: F811
    kid, cid = world["kid"], world["cid"]
    chat(client, kid, cid, "billi", step=1)
    chat(client, kid, cid, "billi", step=1, tries=1)
    f = client.get(f"/api/class/{cid}/dashboard", params={"teacher_id": world["tid"]}).json()["review"][0]
    assert client.post(f"/api/flags/{f['id']}", json={"teacher_id": world["tid"], "action": "ok"}).status_code == 200
    assert chat(client, kid, cid, "billi", step=1)["match"]["kind"] == "dialect"   # now recognised for this picture


def test_only_the_owning_teacher_can_resolve_flags(client, world):  # noqa: F811
    chat(client, world["kid"], world["cid"], "billi", step=1)
    chat(client, world["kid"], world["cid"], "billi", step=1, tries=1)
    f = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()["review"][0]
    other = client.post("/api/teacher/login", json={"name": "Raj", "email": "raj@x.in"}).json()["teacher_id"]
    assert client.post(f"/api/flags/{f['id']}", json={"teacher_id": other, "action": "ok"}).status_code == 404
    assert client.post(f"/api/flags/{f['id']}", json={"teacher_id": world["tid"], "action": "boom"}).status_code == 400


# ---------- teacher-added words / concepts ----------

def add_word(client, w, **kw):  # noqa: F811
    body = {"teacher_id": w["tid"], "word": "बरसाती", "meaning": "raincoat", "emoji": "🧥", "kind": "homework",
            "note": "Talk about wearing it in the rain", **kw}
    r = client.post(f"/api/class/{w['cid']}/custom-words", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_teacher_words_come_first_and_chintu_teaches_them(client, world):  # noqa: F811
    cw = add_word(client, world)
    items = client.get("/api/items", params={"child_id": world["kid"], "class_id": world["cid"]}).json()["items"]
    assert items[0]["id"] == f"c_{cw['id']}" and items[0]["custom"] and items[0]["textbook"] == "बरसाती"
    g = client.post("/api/greet", json={"child_id": world["kid"], "class_id": world["cid"]}).json()
    assert g["item_id"] == f"c_{cw['id']}"                              # homework is Chintu's first topic
    s = client.post("/api/chat/start", json={"child_id": world["kid"], "class_id": world["cid"], "item_id": g["item_id"]})
    assert s.status_code == 200 and "🧥" in s.json()["say"]
    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert any(i["id"] == f"c_{cw['id']}" for i in d["items"])          # tracked like any other word
    assert client.get(f"/api/class/{world['cid']}/custom-words", params={"teacher_id": world["tid"]}).json()[0]["word"] == "बरसाती"


def test_word_for_one_student_only(client, world):  # noqa: F811
    other = join(client, world["class"]["code"], name="Sona")
    cw = add_word(client, world, child_id=other["kid"]["id"])
    mine = client.get("/api/items", params={"child_id": world["kid"], "class_id": world["cid"]}).json()["items"]
    hers = client.get("/api/items", params={"child_id": other["kid"]["id"], "class_id": world["cid"]}).json()["items"]
    assert all(not i["custom"] for i in mine) and hers[0]["id"] == f"c_{cw['id']}"


def test_custom_word_validation_and_delete(client, world):  # noqa: F811
    bad = {"teacher_id": world["tid"], "word": "ok", "kind": "weird"}
    assert client.post(f"/api/class/{world['cid']}/custom-words", json=bad).status_code == 400
    assert client.post(f"/api/class/{world['cid']}/custom-words", json={**bad, "kind": "homework", "word": "chutiya"}).status_code == 400
    other = client.post("/api/teacher/login", json={"name": "Raj", "email": "raj@x.in"}).json()["teacher_id"]
    assert client.post(f"/api/class/{world['cid']}/custom-words", json={"teacher_id": other, "word": "x"}).status_code == 404
    cw = add_word(client, world)
    assert client.delete(f"/api/class/{world['cid']}/custom-words/{cw['id']}", params={"teacher_id": world["tid"]}).status_code == 200
    items = client.get("/api/items", params={"child_id": world["kid"], "class_id": world["cid"]}).json()["items"]
    assert not any(i["custom"] for i in items)


def test_custom_words_survive_a_restart(client, world):  # noqa: F811
    cw = add_word(client, world)
    core.ITEMS.pop(f"c_{cw['id']}")
    core.load_custom()                                                  # what the server does on start
    assert f"c_{cw['id']}" in core.ITEMS


def test_mixup_is_caught_even_when_the_class_language_is_different(client, world):  # noqa: F811
    cl = new_class(client, world, language="gu")                        # Gujarati class, Bhojpuri child
    j = join(client, cl["code"], language="bho")
    kid, cid = j["kid"]["id"], j["class_id"]
    chat(client, kid, cid, "billi", step=1)
    chat(client, kid, cid, "billi", step=1, tries=1)                    # says the Hindi word for "cat" for an umbrella
    d = client.get(f"/api/class/{cid}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert d["review"] and d["review"][0]["said"] == "billi" and d["review"][0]["word"] == "छतरी"
