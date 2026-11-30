"""Chintu's voice. Free neural voices through the edge-tts library (no API key). If the library or the network is
unavailable the endpoint answers 503 and the app falls back to the device's own voice, so nothing breaks."""
import asyncio
import re

import httpx
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from . import config

router = APIRouter(prefix="/api", tags=["tts"])

# locale -> (bright female voice, male voice). pa-IN and or-IN have no neural voice, so they use Hindi.
VOICES = {
    "hi-IN": ("hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
    "gu-IN": ("gu-IN-DhwaniNeural", "gu-IN-NiranjanNeural"),
    "bn-IN": ("bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
    "mr-IN": ("mr-IN-AarohiNeural", "mr-IN-ManoharNeural"),
    "ta-IN": ("ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
    "te-IN": ("te-IN-ShrutiNeural", "te-IN-MohanNeural"),
    "kn-IN": ("kn-IN-SapnaNeural", "kn-IN-GaganNeural"),
    "ml-IN": ("ml-IN-SobhanaNeural", "ml-IN-MidhunNeural"),
    "en-IN": ("en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
    "ur-IN": ("ur-IN-GulNeural", "ur-IN-SalmanNeural"),
}
# style -> (rate, pitch): "cub" is a higher, bouncier voice that reads as a child; "calm" is the plain voice
STYLES = {"cub": ("+8%", "+35Hz"), "calm": ("+0%", "+0Hz")}
_EMOJI = re.compile(r"[\U0001F000-\U0001FAFF☀-➿️“”·]")


class Say(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    lang: str = "hi-IN"
    style: str = "cub"


def voice_for(lang: str, style: str) -> str:
    pair = VOICES.get(lang) or VOICES["hi-IN"]
    return pair[1] if style == "man" else pair[0]


_eleven_cache: dict[str, bytes] = {}   # same line twice costs no credits
_eleven_down_until = 0.0


async def eleven(text: str, lang: str) -> bytes | None:
    """Optional premium voice (ElevenLabs, English and Hindi only). None means: use the free voice instead."""
    global _eleven_down_until
    import time
    code = lang.split("-")[0]
    voice = {"en": config.ELEVENLABS_VOICE_EN, "hi": config.ELEVENLABS_VOICE_HI}.get(code)
    if not config.ELEVENLABS_API_KEY or not voice or time.time() < _eleven_down_until:
        return None
    key = f"{voice}|{text}"
    if key in _eleven_cache:
        return _eleven_cache[key]
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}", params={"output_format": "mp3_44100_64"},
                             headers={"xi-api-key": config.ELEVENLABS_API_KEY},
                             json={"text": text, "model_id": config.ELEVENLABS_MODEL})
        if r.status_code == 200 and r.content:
            if len(_eleven_cache) > 200:
                _eleven_cache.pop(next(iter(_eleven_cache)))
            _eleven_cache[key] = r.content
            return r.content
        _eleven_down_until = time.time() + 300   # quota used up, voice not allowed on this plan, bad key: pause 5 minutes
    except Exception:  # noqa: BLE001
        _eleven_down_until = time.time() + 60
    return None


@router.post("/tts")
async def tts(body: Say):
    if body.style == "cub":
        premium = await eleven(_EMOJI.sub(" ", body.text).strip(), body.lang)
        if premium:
            return Response(premium, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=86400"})
    try:
        import edge_tts
    except ImportError:
        raise HTTPException(503, "voice engine not installed")
    text = _EMOJI.sub(" ", body.text).strip()
    if not text:
        raise HTTPException(400, "nothing to say")
    rate, pitch = STYLES.get(body.style, STYLES["cub"])
    audio = bytearray()
    try:
        async def run():
            async for ch in edge_tts.Communicate(text, voice_for(body.lang, body.style), rate=rate, pitch=pitch).stream():
                if ch["type"] == "audio":
                    audio.extend(ch["data"])
        await asyncio.wait_for(run(), timeout=12)
    except Exception:
        raise HTTPException(503, "voice service unreachable")
    if not audio:
        raise HTTPException(503, "voice service returned nothing")
    return Response(bytes(audio), media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=86400"})
