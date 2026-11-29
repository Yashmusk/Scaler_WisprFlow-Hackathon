import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

WISPR_API_KEY = os.getenv("WISPR_API_KEY", "").strip()
WISPR_BASE_URL = os.getenv("WISPR_BASE_URL", "https://platform-api.wisprflow.ai/api/v1/dash").rstrip("/")
WISPR_LANGUAGE = os.getenv("WISPR_LANGUAGE", "hi").strip()
DB_PATH = os.getenv("DB_PATH", str(ROOT / "backend" / "bolisetu.db"))
CURRICULUM_PATH = ROOT / "backend" / "data" / "curriculum.json"

# Without a key the app runs in mock mode: the client sends typed text instead of audio.
MOCK_MODE = not WISPR_API_KEY
