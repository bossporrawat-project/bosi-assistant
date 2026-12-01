"""Configuration for Bosi Thai AI Desk Robot Backend (Local & Vercel Serverless)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
IS_VERCEL = bool(os.getenv("VERCEL"))
DATA_DIR = Path("/tmp/bosi_data") if IS_VERCEL else (BASE_DIR / "data")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_dotenv(env_path: Path) -> None:
    """Lightweight .env loader (no external dependency required)."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")


@dataclass
class Settings:
    assistant_name: str = os.getenv("BOSI_NAME", "Bosi")
    default_user_name: str = os.getenv("BOSI_USER_NAME", "คุณ")
    db_path: Path = Path(os.getenv("BOSI_DB_PATH", str(DATA_DIR / "bosi.db")))

    # Primary AI Provider: "ollama" (free local AI) | "gemini" (Google AI Studio)
    ai_provider: str = os.getenv("BOSI_AI_PROVIDER", "ollama")

    # Free LLM options: Ollama Local (primary) or Gemini Free Tier
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "")

    # Free Thai Voice via Edge-TTS
    tts_voice: str = os.getenv("BOSI_TTS_VOICE", "th-TH-NiwatNeural")

    # Playwright Browser Agent (local PC / Raspberry Pi)
    browser_headless: bool = os.getenv("BOSI_BROWSER_HEADLESS", "true").lower() == "true"
    browser_live_scrape: bool = (not IS_VERCEL) and (os.getenv("BOSI_LIVE_SCRAPE", "false").lower() == "true")

    # Home Assistant (Smart Home & Away Mode)
    ha_url: str = os.getenv("HOME_ASSISTANT_URL", "")
    ha_token: str = os.getenv("HOME_ASSISTANT_TOKEN", "")

    # Duffel API v2 (Real Aircraft SeatMap API — Free Self-Service Sandbox at app.duffel.com)
    duffel_api_token: str = os.getenv("DUFFEL_API_TOKEN", "")

    # Optional: Amadeus Enterprise API (Self-Service portal was decommissioned July 17, 2026)
    amadeus_client_id: str = os.getenv("AMADEUS_CLIENT_ID", "")
    amadeus_client_secret: str = os.getenv("AMADEUS_CLIENT_SECRET", "")
    amadeus_env: str = os.getenv("AMADEUS_ENV", "production")


settings = Settings()
