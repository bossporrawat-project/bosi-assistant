"""FastAPI Backend Server for Bosi — Thai AI Desk Robot."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from .browser_agent import BosiBrowserAgent
from .config import BASE_DIR, settings
from .llm import BosiBrain
from .memory import BosiMemoryStore
from .smarthome import SmartHomeController
from .voice import synthesize_thai_mp3

app = FastAPI(title="Bosi Thai AI Desk Robot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

store = BosiMemoryStore()
agent = BosiBrowserAgent(store)
smarthome = SmartHomeController(store)
brain = BosiBrain(store, agent, smarthome)


class ChatRequest(BaseModel):
    message: str
    history: list[dict[str, str]] = []
    gemini_api_key: str | None = None
    ollama_url: str | None = None
    ollama_model: str | None = None
    ai_provider: str = "ollama"
    user_name: str | None = None
    location: dict[str, Any] | None = None
    pending_booking: dict[str, Any] | None = None
    client_memories: list[dict[str, Any]] | None = None


class LocationRequest(BaseModel):
    lat: float
    lon: float


class ApproveRequest(BaseModel):
    seat: str | None = None
    selectedIdx: int | None = None
    draft: dict[str, Any] | None = None


class MemoryCreateRequest(BaseModel):
    text: str
    tag: str = "กำหนดเอง"


class PreferenceUpdateRequest(BaseModel):
    user_name: str | None = None
    seat_preference: str | None = None
    parcel_instruction: str | None = None


class AwayRequest(BaseModel):
    days: int = 7


class DoorbellRequest(BaseModel):
    courier_msg: str = "สวัสดีครับ มีพัสดุมาส่งห้อง 3B ครับ"


class TtsRequest(BaseModel):
    text: str
    voice: str | None = None


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    for rel in ("public/index.html", "frontend/index.html"):
        index_file = BASE_DIR / rel
        if index_file.exists():
            return FileResponse(index_file)
    raise HTTPException(status_code=404, detail="Frontend index.html not found")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "assistant": settings.assistant_name,
        "aiProvider": settings.ai_provider,
        "geminiConfigured": bool(settings.gemini_api_key),
        "ollamaConfigured": bool(settings.ollama_model),
        "ollamaModel": settings.ollama_model,
        "homeAssistantConnected": smarthome.home_assistant_connected,
        "liveBrowserScrape": settings.browser_live_scrape,
    }


@app.get("/api/state")
def get_full_state() -> dict[str, Any]:
    return {
        "assistant": settings.assistant_name,
        "emotion": brain.last_emotion,
        "preferences": store.get_preferences(),
        "memories": store.list_memories(),
        "bookings": store.list_bookings(),
        "pendingBooking": agent.pending_booking,
        "smarthome": smarthome.get_state(),
    }


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    if req.pending_booking and not agent.pending_booking:
        agent.pending_booking = req.pending_booking
    return await brain.process_message(
        req.message,
        history=req.history,
        gemini_api_key=req.gemini_api_key,
        ollama_url=req.ollama_url,
        ollama_model=req.ollama_model,
        ai_provider=req.ai_provider,
        user_name_override=req.user_name,
        location=req.location,
        client_memories=req.client_memories,
    )


@app.post("/api/location/reverse")
def reverse_location(req: LocationRequest) -> dict[str, Any]:
    from .location import fetch_weather, reverse_geocode

    info = reverse_geocode(req.lat, req.lon)
    info["weather"] = fetch_weather(req.lat, req.lon)
    return info


class GeminiTestRequest(BaseModel):
    gemini_api_key: str | None = None


class OllamaTestRequest(BaseModel):
    ollama_url: str | None = None
    ollama_model: str | None = None


@app.post("/api/test-ollama")
def test_ollama(req: OllamaTestRequest) -> dict[str, Any]:
    return brain.probe_ollama(
        ollama_url_override=req.ollama_url,
        ollama_model_override=req.ollama_model,
    )


@app.post("/api/test-gemini")
def test_gemini(req: GeminiTestRequest) -> dict[str, Any]:
    reply, status = brain.probe_gemini(
        user_text="สวัสดี ตอบสั้นๆ ว่าพร้อมคุยแล้วครับ",
        api_key_override=req.gemini_api_key,
    )
    return {"ok": reply is not None, "status": status, "reply": reply}


@app.get("/api/youtube/lookup")
def youtube_lookup(q: str) -> dict[str, Any]:
    from .lifestyle import _fetch_youtube_video_id

    vid = _fetch_youtube_video_id(q)
    return {"query": q, "youtubeId": vid}


class FlightDateRequest(BaseModel):
    origin: str
    destination: str
    date_iso: str


@app.post("/api/agent/flight-date")
async def search_flight_by_date(req: FlightDateRequest) -> dict[str, Any]:
    draft = await agent.search_flights(
        query=f"จองตั๋วจาก {req.origin} ไป {req.destination} {req.date_iso}",
        date_iso_override=req.date_iso,
        origin_override=req.origin,
        dest_override=req.destination,
    )
    return {"draft": draft}


class HotelDateRequest(BaseModel):
    city: str
    date_iso: str
    nights: int = 2


@app.post("/api/agent/hotel-date")
async def search_hotel_by_date(req: HotelDateRequest) -> dict[str, Any]:
    draft = await agent.search_hotels(
        query=f"จองโรงแรม {req.city} {req.nights} คืน {req.date_iso}",
        date_iso_override=req.date_iso,
        nights_override=req.nights,
        city_override=req.city,
    )
    return {"draft": draft}


class SeatMapRequest(BaseModel):
    origin: str
    destination: str
    date_iso: str
    duffel_api_token: str | None = None
    amadeus_client_id: str | None = None
    amadeus_client_secret: str | None = None
    amadeus_env: str = "production"


class DuffelTestRequest(BaseModel):
    duffel_api_token: str | None = None


@app.post("/api/test-duffel")
def test_duffel(req: DuffelTestRequest) -> dict[str, Any]:
    from .duffel_client import test_duffel_token

    return test_duffel_token(req.duffel_api_token)


@app.post("/api/agent/seatmap")
def get_real_seatmap(req: SeatMapRequest) -> dict[str, Any]:
    from .duffel_client import fetch_duffel_seatmap

    if req.duffel_api_token or settings.duffel_api_token or not (req.amadeus_client_id and req.amadeus_client_secret):
        return fetch_duffel_seatmap(
            origin_iata=req.origin,
            dest_iata=req.destination,
            date_iso=req.date_iso,
            api_token=req.duffel_api_token,
        )

    from .amadeus_client import fetch_real_seatmap

    return fetch_real_seatmap(
        origin_iata=req.origin,
        dest_iata=req.destination,
        date_iso=req.date_iso,
        client_id=req.amadeus_client_id,
        client_secret=req.amadeus_client_secret,
        env_mode=req.amadeus_env,
    )


class HAConnectRequest(BaseModel):
    ha_url: str | None = None
    ha_token: str | None = None


class HAToggleRequest(BaseModel):
    entity_id: str
    turn_on: bool
    ha_url: str | None = None
    ha_token: str | None = None


@app.post("/api/smarthome/ha-connect")
def connect_home_assistant(req: HAConnectRequest) -> dict[str, Any]:
    return smarthome.fetch_live_ha_devices(ha_url=req.ha_url, ha_token=req.ha_token)


@app.post("/api/smarthome/ha-toggle")
def toggle_home_assistant(req: HAToggleRequest) -> dict[str, Any]:
    return smarthome.toggle_live_ha_entity(
        entity_id=req.entity_id,
        turn_on=req.turn_on,
        ha_url=req.ha_url,
        ha_token=req.ha_token,
    )


@app.post("/api/agent/approve")
def approve_booking(req: ApproveRequest) -> dict[str, Any]:
    if req.draft and not agent.pending_booking:
        agent.pending_booking = req.draft
    confirmed = agent.approve_pending(seat=req.seat, selected_idx=req.selectedIdx)
    if not confirmed:
        raise HTTPException(status_code=404, detail="ไม่มีรายการจองที่รออนุมัติ")
    brain.last_emotion = "happy"
    return {"booking": confirmed, "bookings": store.list_bookings()}


@app.post("/api/agent/cancel")
def cancel_booking() -> dict[str, Any]:
    cancelled = agent.cancel_pending()
    brain.last_emotion = "idle"
    return {"cancelled": cancelled}


@app.get("/api/calendar/{ref_code}.ics")
def download_ics(ref_code: str) -> Response:
    ics = agent.generate_ics(ref_code)
    if not ics:
        raise HTTPException(status_code=404, detail="ไม่พบรหัสการจอง")
    return PlainTextResponse(
        content=ics,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="bosi-{ref_code}.ics"'},
    )


@app.get("/api/memories")
def list_memories() -> dict[str, Any]:
    return {"memories": store.list_memories(), "preferences": store.get_preferences()}


@app.post("/api/memories")
def create_memory(req: MemoryCreateRequest) -> dict[str, Any]:
    item = store.add_memory(req.text, req.tag)
    return {"memory": item, "memories": store.list_memories()}


@app.delete("/api/memories/{memory_id}")
def remove_memory(memory_id: str) -> dict[str, Any]:
    deleted = store.delete_memory(memory_id)
    return {"deleted": deleted, "memories": store.list_memories()}


@app.put("/api/preferences")
def update_preferences(req: PreferenceUpdateRequest) -> dict[str, Any]:
    if req.user_name:
        store.set_preference("user_name", req.user_name.strip())
    if req.seat_preference in ("aisle", "window"):
        store.set_preference("seat_preference", req.seat_preference)
    if req.parcel_instruction:
        store.set_preference("parcel_instruction", req.parcel_instruction.strip())
    return {"preferences": store.get_preferences(), "memories": store.list_memories()}


@app.get("/api/smarthome")
def get_smarthome() -> dict[str, Any]:
    return smarthome.get_state()


@app.post("/api/smarthome/device/{device_id}/toggle")
def toggle_device(device_id: str) -> dict[str, Any]:
    dev = smarthome.toggle_device(device_id)
    if not dev:
        raise HTTPException(status_code=404, detail="ไม่พบอุปกรณ์")
    return {"device": dev, "smarthome": smarthome.get_state()}


@app.post("/api/smarthome/away")
def start_away(req: AwayRequest) -> dict[str, Any]:
    brain.last_emotion = "away"
    return smarthome.activate_away_mode(req.days)


@app.post("/api/smarthome/welcome")
def welcome() -> dict[str, Any]:
    brain.last_emotion = "love"
    return smarthome.welcome_home()


@app.post("/api/doorbell/event")
def doorbell_event(req: DoorbellRequest) -> dict[str, Any]:
    brain.last_emotion = "speaking"
    return smarthome.handle_doorbell(req.courier_msg)


@app.post("/api/tts")
async def tts_thai(req: TtsRequest) -> Response:
    audio = await synthesize_thai_mp3(req.text, req.voice)
    if audio is None:
        raise HTTPException(status_code=501, detail="edge-tts ยังไม่ได้ติดตั้ง (ใช้เสียงเบราว์เซอร์แทนได้)")
    return Response(content=audio, media_type="audio/mpeg")


@app.get("/api/hardware/state")
def hardware_sync() -> dict[str, Any]:
    """Lightweight endpoint polled by ESP32 / Raspberry Pi OLED desk robot."""
    return {
        "name": settings.assistant_name,
        "emotion": brain.last_emotion,
        "awayMode": smarthome.away_mode,
        "awayDays": smarthome.away_days,
    }
