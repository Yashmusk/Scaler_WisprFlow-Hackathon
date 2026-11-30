from tests.test_api import client, say, world  # noqa: F401  (shared fixtures)


def test_unknown_word_goes_to_family_and_teacher(client, world):  # noqa: F811
    first = say(client, world, stage="ask", text="बरसाती")
    assert "पक्का" in first["say"]                       # Chintu insists once: "are you sure?"
    assert client.get(f"/api/kid/{world['kid']}/checks").json() == []   # nothing sent yet
    say(client, world, stage="ask", text="बरसाती", tries=1)
    checks = client.get(f"/api/kid/{world['kid']}/checks").json()
    assert checks and checks[0]["heard"] == "बरसाती"
    tok = checks[0]["token"]

    info = client.get(f"/api/verify/{tok}").json()          # public page for the parent, no login
    assert info["child"] == "Riya" and info["textbook"] == "छतरी"
    assert client.post(f"/api/verify/{tok}", json={"voter": "Dadi", "verdict": "correct"}).status_code == 200
    assert client.post(f"/api/verify/{tok}", json={"verdict": "maybe"}).status_code == 400
    assert client.get("/api/verify/nope").status_code == 404

    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert d["new_words"][0]["votes"] == [{"voter": "Dadi", "verdict": "correct", "suggestion": None}]


def test_memory_is_visible_and_deletable(client, world):  # noqa: F811
    say(client, world, stage="ask", text="छाता")
    say(client, world, stage="explain", text="बारिश में सर पर रखते हैं", home_word="छाता")
    say(client, world, stage="practice", text="छतरी", home_word="छाता")
    m = client.get(f"/api/kid/{world['kid']}/memory").json()
    assert m["learned"] == ["छतरी"] and any("छाता" in h for h in m["home_words"])
    assert m["counts"]["answers"] == 3 and m["counts"]["mastered"] == 1
    assert any(x["role"] == "child" for x in m["messages"])
    assert client.delete(f"/api/kid/{world['kid']}/memory").status_code == 200
    m = client.get(f"/api/kid/{world['kid']}/memory").json()
    assert m["learned"] == [] and m["messages"] == [] and m["counts"]["answers"] == 3   # teacher progress stays
    assert client.delete(f"/api/kid/{world['kid']}").status_code == 200
    assert client.get(f"/api/kid/{world['kid']}/memory").status_code == 404


def test_dictionary_for_wispr_flow(client, world):  # noqa: F811
    w = client.get(f"/api/kid/{world['kid']}/dictionary").json()["words"]
    assert "छतरी" in w and "छाता" in w and len(w) == len(set(w)) > 80
