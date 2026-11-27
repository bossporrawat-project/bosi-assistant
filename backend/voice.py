"""Free natural Thai Text-to-Speech via Microsoft Edge-TTS (no API key required)."""
from __future__ import annotations

import io
import re
from .config import settings

try:
    import edge_tts  # type: ignore
except ImportError:  # pragma: no cover
    edge_tts = None


def clean_speech_text(text: str) -> str:
    """Strip markdown formatting and emoji so Thai TTS reads smoothly."""
    cleaned = re.sub(r"[*_`#]", "", text)
    cleaned = re.sub(r"[✈️🏨🍣🏠🔔❤️📅🧠✅❌💡🛋️❄️🪴🔒📷🤖]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


async def synthesize_thai_mp3(text: str, voice: str | None = None) -> bytes | None:
    """Return MP3 bytes synthesized in natural Thai, or None if edge-tts isn't installed."""
    if edge_tts is None:
        return None
    spoken = clean_speech_text(text)
    if not spoken:
        return None
    target_voice = voice or settings.tts_voice
    communicator = edge_tts.Communicate(spoken, voice=target_voice, rate="+5%")
    buffer = io.BytesIO()
    async for chunk in communicator.stream():
        if chunk["type"] == "audio":
            buffer.write(chunk["data"])
    return buffer.getvalue()
