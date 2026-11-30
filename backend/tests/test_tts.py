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


def test_elevenlabs_used_then_falls_back(client, monkeypatch):  # noqa: F811
    import httpx
    from app import config, routes_tts
    monkeypatch.setattr(config, "ELEVENLABS_API_KEY", "k")
    monkeypatch.setattr(routes_tts, "_eleven_down_until", 0.0)
    calls = []

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def post(self, url, **kw):
            calls.append(url)
            return httpx.Response(200, content=b"mp3bytes")
    monkeypatch.setattr(routes_tts.httpx, "AsyncClient", FakeClient)
    r = client.post("/api/tts", json={"text": "hello friend", "lang": "en-IN"})
    assert r.status_code == 200 and r.content == b"mp3bytes" and config.ELEVENLABS_VOICE_EN in calls[0]
    # Gujarati has no ElevenLabs voice configured: it must not call ElevenLabs
    n = len(calls)
    client.post("/api/tts", json={"text": "કેમ છો", "lang": "gu-IN"})
    assert len(calls) == n
