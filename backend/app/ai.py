"""Free-tier AI providers with automatic fallback. Speech: Wispr Flow (if a key is set), then Groq Whisper, then Gemini.
Chat/memory: Groq first (fast and dependable), then Gemini.

Every function raises AIError only after all configured providers failed, so callers can fall back to
scripted lines. With no keys at all nothing here is called.
"""
import base64
import re
import time

import httpx

from . import config, wispr
from .languages import Lang


class AIError(Exception):
    pass


_gemini_down_until = 0.0   # when Gemini is overloaded, skip it for a minute and use the next provider straight away


def _gemini_ok() -> bool:
    return bool(config.GEMINI_API_KEY) and time.time() >= _gemini_down_until


def _gemini_failed() -> None:
    global _gemini_down_until
    _gemini_down_until = time.time() + 60


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


_dead_models: set[str] = set()   # models that answered 404 ("no longer available to new users"): not tried again


def _gemini_models() -> list[str]:
    # If one model is overloaded (503), slow, or closed to this key (404), the next one is tried automatically.
    pool = [config.GEMINI_MODEL, "gemini-3-flash-preview", "gemini-3.1-flash-lite", "gemini-flash-latest"]
    return [m for m in dict.fromkeys(pool) if m not in _dead_models]


async def _gemini(parts: list[dict], system: str | None, temperature: float, max_tokens: int, json_mode: bool) -> str:
    body: dict = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    last = "no model tried"
    async with httpx.AsyncClient(timeout=8) as client:
        for model in _gemini_models():
            mbody = body
            if model.startswith("gemini-2.5"):   # no hidden "thinking": it is slow and can eat the whole reply budget
                mbody = {**body, "generationConfig": {**body["generationConfig"], "thinkingConfig": {"thinkingBudget": 0}}}
            elif model.startswith("gemini-3"):
                mbody = {**body, "generationConfig": {**body["generationConfig"], "thinkingConfig": {"thinkingLevel": "minimal"}}}
            try:
                r = await client.post(
                    GEMINI_URL.format(model=model), json=mbody, headers={"x-goog-api-key": config.GEMINI_API_KEY}
                )
            except httpx.HTTPError as e:
                last = f"{model}: {type(e).__name__} {e}"
                continue
            if r.status_code == 200:
                try:
                    return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]).strip()
                except (KeyError, IndexError):
                    last = f"empty reply from {model}"
                    continue
            last = f"Gemini {r.status_code}: {r.text[:160]}"
            if r.status_code == 404:
                _dead_models.add(model)
    raise AIError(last)


async def _groq_chat(messages: list[dict], temperature: float, max_tokens: int, json_mode: bool) -> str:
    body: dict = {
        "model": config.GROQ_CHAT_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if "gpt-oss" in config.GROQ_CHAT_MODEL:
        body["reasoning_effort"] = "low"   # fast answers; this is a children's chat, not a puzzle
        body["max_tokens"] = max_tokens + 300   # reasoning tokens count towards the limit
    async with httpx.AsyncClient(timeout=25) as client:
        r = await client.post(GROQ_CHAT_URL, json=body, headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"})
    if r.status_code != 200:
        raise AIError(f"Groq {r.status_code}: {r.text[:160]}")
    return r.json()["choices"][0]["message"]["content"].strip()


async def complete(
    system: str, user: str, *, temperature: float = 0.7, max_tokens: int = 400, json_mode: bool = False
) -> str:
    """One LLM call with fallback. Returns text (JSON text when json_mode)."""
    errors = []
    if config.GROQ_API_KEY:
        try:
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            return await _groq_chat(msgs, temperature, max_tokens, json_mode)
        except (AIError, httpx.HTTPError) as e:
            errors.append(str(e))
    if _gemini_ok():
        try:
            return await _gemini([{"text": user}], system, temperature, max_tokens, json_mode)
        except (AIError, httpx.HTTPError) as e:
            errors.append(str(e))
            _gemini_failed()
    raise AIError("; ".join(errors) or "no LLM key configured")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().strip('"“”`')).strip()


async def transcribe(audio_b64: str, lang: Lang, hints: list[str]) -> str:
    """Speech to text for a 16 kHz mono WAV. `hints` = words likely to be spoken (textbook + dialect forms)."""
    errors = []
    if config.WISPR_API_KEY:
        try:
            return await wispr.transcribe(audio_b64, hints, lang.whisper or "hi")
        except (wispr.WisprError, httpx.HTTPError) as e:
            errors.append(str(e))
    if config.GROQ_API_KEY:
        try:
            data = {"model": config.GROQ_STT_MODEL, "response_format": "json", "temperature": "0"}
            if lang.whisper:
                data["language"] = lang.whisper
            if hints:
                data["prompt"] = ", ".join(hints)[:220]
            files = {"file": ("speech.wav", base64.b64decode(audio_b64), "audio/wav")}
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(
                    GROQ_STT_URL, data=data, files=files, headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"}
                )
            if r.status_code == 200:
                return _clean(r.json().get("text", ""))
            errors.append(f"Groq STT {r.status_code}: {r.text[:160]}")
        except httpx.HTTPError as e:
            errors.append(str(e))
    if _gemini_ok():
        prompt = (
            f"Transcribe this short audio of a child or elder speaking {lang.name}. "
            f"Write exactly what was said in the native script of {lang.name}, with no translation and no "
            f"extra commentary. Do not 'correct' dialect words. Words likely to appear: {', '.join(hints)}. "
            "If there is no speech, reply with an empty string."
        )
        try:
            text = await _gemini(
                [{"text": prompt}, {"inline_data": {"mime_type": "audio/wav", "data": audio_b64}}],
                None, 0.0, 200, False,
            )
            return _clean(text)
        except (AIError, httpx.HTTPError) as e:
            errors.append(str(e))
            _gemini_failed()
    raise AIError("; ".join(errors) or "no speech provider configured")


async def polish(line: str, lang: Lang, memory: str = "", purpose: str = "reply") -> str:
    """Let the LLM say a scripted Chintu line naturally in `lang` (and use memory). Falls back to `line`."""
    if not config.HAS_LLM:
        return line
    system = (
        "You are Chintu, a warm, playful cartoon tiger cub who is a friend of a young child (age 6-9) in India. "
        "You are learning words from the child. Never correct the child's home word; both words are right. "
        "Keep it to 1-2 short sentences with at most one emoji. Output only what Chintu says."
    )
    user = (
        f"Say the following in {lang.name} ({lang.native}), in the script of that language, keeping every word "
        f"that is the lesson word exactly as written. Purpose: {purpose}.\n"
        f"Line: {line}\n"
        + (f"What you remember about this child (use it only if natural): {memory}\n" if memory else "")
    )
    try:
        out = _clean(await complete(system, user, temperature=0.8, max_tokens=160))
        return out or line
    except (AIError, httpx.HTTPError):
        return line


async def react(child_said: str, lang: Lang, concept: str) -> str:
    """One short friendly reaction to the child's free explanation, so the chat feels like a real conversation."""
    if not config.HAS_LLM or not child_said.strip():
        return ""
    system = (
        "You are Chintu, a curious cartoon tiger cub learning from a child. Reply with ONE very short, delighted "
        "sentence reacting to what the child explained, in the child's language. No questions, no corrections."
    )
    user = f"Language: {lang.name}. Topic: {concept}. The child said: {child_said}"
    try:
        return _clean(await complete(system, user, temperature=0.8, max_tokens=60))
    except (AIError, httpx.HTTPError):
        return ""
