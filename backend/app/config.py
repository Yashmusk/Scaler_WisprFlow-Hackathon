"""Settings. Every key is optional: with no keys the app still starts (mock mode: tap/type answers)."""
import os
from pathlib import Path

from dotenv import load_dotenv

try:   # use the operating system's certificate store (fixes HTTPS behind antivirus / school / office proxies)
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


# Free keys: Gemini -> https://aistudio.google.com/apikey , Groq -> https://console.groq.com/keys
GEMINI_API_KEY = _env("GEMINI_API_KEY")
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-3-flash-preview")
GROQ_API_KEY = _env("GROQ_API_KEY")
GROQ_CHAT_MODEL = _env("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
GROQ_STT_MODEL = _env("GROQ_STT_MODEL", "whisper-large-v3")

# Optional, only if you have Wispr Flow API access.
WISPR_API_KEY = _env("WISPR_API_KEY")
WISPR_BASE_URL = _env("WISPR_BASE_URL", "https://platform-api.wisprflow.ai/api/v1/dash").rstrip("/")

# Optional: a webhook (Telegram/Discord/Slack/Make) that also gets safety alerts instantly.
ALERT_WEBHOOK_URL = _env("ALERT_WEBHOOK_URL")

ELEVENLABS_API_KEY = _env("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_EN = _env("ELEVENLABS_VOICE_EN", "4iqKdEXMW8NRF8USiS3Q")
ELEVENLABS_VOICE_HI = _env("ELEVENLABS_VOICE_HI", "e3FEEanj39p8QCSMe8iV")
ELEVENLABS_MODEL = _env("ELEVENLABS_MODEL", "eleven_flash_v2_5")
SUPABASE_URL = _env("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = _env("SUPABASE_SERVICE_KEY", "")
SUPABASE_BUCKET = _env("SUPABASE_BUCKET", "bolona")
DB_PATH = _env("DB_PATH", str(ROOT / "backend" / "bolona.db"))
CURRICULUM_PATH = ROOT / "backend" / "data" / "curriculum.json"
# Built frontend; in Docker it is copied next to the backend.
DIST = Path(_env("FRONTEND_DIST", str(ROOT / "frontend" / "dist")))

# True when no speech/LLM provider is configured: the client sends typed text instead of audio.
MOCK_MODE = not (GEMINI_API_KEY or GROQ_API_KEY or WISPR_API_KEY)
# An LLM (Gemini or Groq) makes Chintu's replies and memory smarter; without it templates are used.
HAS_LLM = bool(GEMINI_API_KEY or GROQ_API_KEY)
