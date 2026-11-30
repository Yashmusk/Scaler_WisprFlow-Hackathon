from app.routes_tts import voice_for
from tests.test_api import client  # noqa: F401


def test_voice_choice():
    assert voice_for("gu-IN", "cub") == "gu-IN-DhwaniNeural"
    assert voice_for("pa-IN", "cub") == "hi-IN-SwaraNeural"   # no Punjabi voice: Hindi
    assert voice_for("hi-IN", "man") == "hi-IN-MadhurNeural"


def test_tts_degrades_to_503_when_service_fails(client, monkeypatch):  # noqa: F811
    import edge_tts

    class Broken:
        def __init__(self, *a, **k): pass
        async def stream(self):
            raise OSError("offline")
            yield
    monkeypatch.setattr(edge_tts, "Communicate", Broken)
    assert client.post("/api/tts", json={"text": "नमस्ते", "lang": "hi-IN"}).status_code == 503
    assert client.post("/api/tts", json={"text": "😀", "lang": "hi-IN"}).status_code == 400
