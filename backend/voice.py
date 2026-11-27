"""Free natural Thai Text-to-Speech via Microsoft Edge-TTS with Thai pronunciation normalization."""
from __future__ import annotations

import io
import re
from .config import settings

try:
    import edge_tts  # type: ignore
except ImportError:  # pragma: no cover
    edge_tts = None


PRONUNCIATION_MAP = [
    (r"\bBosi\b", "โบซี่"),
    (r"\bYouTube Music\b", "ยูทูป มิวสิค"),
    (r"\bYouTube\b", "ยูทูป"),
    (r"\bNetflix\b", "เน็ตฟลิกซ์"),
    (r"\bDisney\+", "ดิสนีย์พลัส"),
    (r"\bPrime Video\b", "ไพรม์ วิดีโอ"),
    (r"\bSpotify\b", "สปอติฟาย"),
    (r"\bApple Music\b", "แอปเปิ้ล มิวสิค"),
    (r"\bShopee\b", "ช้อปปี้"),
    (r"\bLazada\b", "ลาซาด้า"),
    (r"\bAway Mode\b", "โหมดเฝ้าบ้าน"),
    (r"\bBoarding Pass\b", "บอร์ดดิ้งพาส"),
    (r"\bNonstop\b", "บินตรง"),
]


def clean_speech_text(text: str) -> str:
    """Normalize symbols, prices, units, and names so Thai TTS reads clearly."""
    cleaned = re.sub(r"[*_`#•]", " ", text)
    # Remove emoji / pictographs
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf]", " ", cleaned)
    # Prices & temperatures
    cleaned = re.sub(r"฿\s*([\d,]+)", r"\1 บาท", cleaned)
    cleaned = re.sub(r"(\d+)\s*°C", r"\1 องศา", cleaned)
    cleaned = cleaned.replace("→", " ไป ")
    for pattern, thai_read in PRONUNCIATION_MAP:
        cleaned = re.sub(pattern, thai_read, cleaned, flags=re.IGNORECASE)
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
