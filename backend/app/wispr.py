"""Thin client for the Wispr Flow API (https://api-docs.wisprflow.ai).

The backend holds the org API key and proxies transcription, so the key never
reaches the child's device. `mint_client_token` is there for the WebSocket
streaming path (Boli Guru stories), where the browser talks to Wispr directly.
"""
import httpx

from . import config


class WisprError(Exception):
    pass


def _headers() -> dict:
    return {"Authorization": f"Bearer {config.WISPR_API_KEY}", "Content-Type": "application/json"}


async def transcribe(audio_b64: str, dictionary: list[str]) -> str:
    """Send a base64 16 kHz mono WAV to Wispr and return the transcript text.

    `dictionary` is the curriculum-aware word list for this picture (textbook
    word + known dialect forms) so Wispr recognises dialect words instead of
    "correcting" them.
    """
    body = {
        "audio": audio_b64,
        "language": [config.WISPR_LANGUAGE],
        "context": {
            "app": {"name": "Boli Setu", "type": "other"},
            "dictionary_context": dictionary,
        },
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{config.WISPR_BASE_URL}/api", json=body, headers=_headers())
        if r.status_code in (400, 422) and "properties" in r.text:
            # The OpenAPI spec marks the deprecated `properties` field as required while the
            # prose docs say it's optional. If the server insists, send it (ignored when context is present).
            body["properties"] = {"language": [config.WISPR_LANGUAGE], "dictionary": dictionary}
            r = await client.post(f"{config.WISPR_BASE_URL}/api", json=body, headers=_headers())
    if r.status_code != 200:
        raise WisprError(f"Wispr {r.status_code}: {r.text[:300]}")
    return r.json().get("text", "")


async def mint_client_token(client_id: str, duration_secs: int = 3600) -> dict:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(
            f"{config.WISPR_BASE_URL}/generate_access_token",
            json={"client_id": client_id, "duration_secs": duration_secs},
            headers=_headers(),
        )
    if r.status_code != 200:
        raise WisprError(f"Wispr {r.status_code}: {r.text[:300]}")
    return r.json()
