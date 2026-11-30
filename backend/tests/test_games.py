from tests.test_api import client, world  # noqa: F401  (shared fixtures)


def finish(client, world, game, results):  # noqa: F811
    r = client.post("/api/games/finish", json={"child_id": world["kid"], "class_id": world["cid"], "game": game, "results": results})
    assert r.status_code == 200, r.text
    return r.json()


def test_points_and_levels(client, world):  # noqa: F811
    res = [{"item_id": "chhatri", "correct": True}, {"item_id": "billi", "correct": True}, {"item_id": "roti", "correct": False}]
    r = finish(client, world, "quiz", res)
    assert r["earned"] == 40 and r["bonus"] == 20 and r["points"]["total"] == 40   # 2 x 10 + finish bonus
    for _ in range(2):
        r = finish(client, world, "match", res)
    assert r["points"]["total"] == 120 and r["points"]["level"] == 2 and r["points"]["title"] == "Explorer"
    kid = client.get(f"/api/kid/{world['kid']}").json()
    assert kid["points"]["total"] == 120


def test_game_validation(client, world):  # noqa: F811
    bad = {"child_id": world["kid"], "game": "nope", "results": [{"item_id": "chhatri", "correct": True}]}
    assert client.post("/api/games/finish", json=bad).status_code == 400
    bad["game"] = "quiz"
    bad["results"] = [{"item_id": "zzz", "correct": True}]
    assert client.post("/api/games/finish", json=bad).status_code == 400


def test_items_have_sentences(client, world):  # noqa: F811
    items = client.get("/api/items", params={"child_id": world["kid"], "class_id": world["cid"]}).json()["items"]
    assert all(i["sentence"] for i in items)


def test_teacher_sees_who_needs_support(client, world):  # noqa: F811
    hard = [{"item_id": i, "correct": False} for i in ("chhatri", "ladka", "subah", "billi", "roti", "mendhak")]
    finish(client, world, "quiz", hard)
    # a second child who has joined but not started
    client.post("/api/kid/join", json={"name": "Sona", "class_code": world["class"]["code"]})
    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    need = {s["name"]: s["reasons"] for s in d["insights"]["needs_support"]}
    assert any("accuracy" in r for r in need["Riya"])
    assert "Joined but hasn't started yet" in need["Sona"]
    assert d["games"]["quiz"]["accuracy"] == 0


def test_quiet_achiever(client, world):  # noqa: F811
    ok = [{"item_id": i, "correct": True} for i in ("chhatri", "ladka", "subah", "billi", "roti", "mendhak", "chand", "ped")]
    finish(client, world, "match", ok)
    d = client.get(f"/api/class/{world['cid']}/dashboard", params={"teacher_id": world["tid"]}).json()
    assert [s["name"] for s in d["insights"]["quiet_achievers"]] == ["Riya"]


def test_trace_game_scores(client, world):  # noqa: F811
    r = finish(client, world, "trace", [{"item_id": "chhatri", "correct": True}, {"item_id": "billi", "correct": True}])
    assert r["earned"] == 40 and r["points"]["total"] == 40
