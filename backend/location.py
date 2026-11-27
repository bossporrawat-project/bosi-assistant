"""Free GPS location utilities for Bosi: Thai reverse geocoding (Nominatim), live weather (Open-Meteo), nearest airport, and nearby Maps URLs."""
from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request
from typing import Any


AIRPORT_COORDS: list[dict[str, Any]] = [
    {"code": "BKK", "city": "กรุงเทพฯ (Bangkok)", "lat": 13.6900, "lon": 100.7501},
    {"code": "CNX", "city": "เชียงใหม่ (Chiang Mai)", "lat": 18.7668, "lon": 98.9626},
    {"code": "CEI", "city": "เชียงราย (Chiang Rai)", "lat": 19.9523, "lon": 99.8829},
    {"code": "HKT", "city": "ภูเก็ต (Phuket)", "lat": 8.1132, "lon": 98.3169},
    {"code": "KBV", "city": "กระบี่ (Krabi)", "lat": 8.0991, "lon": 98.9862},
    {"code": "HDY", "city": "หาดใหญ่ (Hat Yai)", "lat": 6.9332, "lon": 100.3929},
    {"code": "USM", "city": "เกาะสมุย (Samui)", "lat": 9.5478, "lon": 100.0623},
    {"code": "KKC", "city": "ขอนแก่น (Khon Kaen)", "lat": 16.4666, "lon": 102.7837},
    {"code": "UTH", "city": "อุดรธานี (Udon Thani)", "lat": 17.3864, "lon": 102.7883},
    {"code": "UBP", "city": "อุบลราชธานี (Ubon Ratchathani)", "lat": 15.2513, "lon": 104.8702},
    {"code": "NNT", "city": "น่าน (Nan)", "lat": 18.8079, "lon": 100.7834},
    {"code": "PHS", "city": "พิษณุโลก (Phitsanulok)", "lat": 16.7829, "lon": 100.2791},
    {"code": "URT", "city": "สุราษฎร์ธานี (Surat Thani)", "lat": 9.1326, "lon": 99.1356},
    {"code": "SIN", "city": "สิงคโปร์ (Singapore)", "lat": 1.3644, "lon": 103.9915},
    {"code": "KUL", "city": "กัวลาลัมเปอร์ (Kuala Lumpur)", "lat": 2.7456, "lon": 101.7072},
    {"code": "NRT", "city": "โตเกียว (Tokyo)", "lat": 35.7720, "lon": 140.3929},
    {"code": "KIX", "city": "โอซาก้า (Osaka)", "lat": 34.4347, "lon": 135.2441},
    {"code": "ICN", "city": "โซล (Seoul)", "lat": 37.4602, "lon": 126.4407},
    {"code": "HKG", "city": "ฮ่องกง (Hong Kong)", "lat": 22.3080, "lon": 113.9185},
    {"code": "TPE", "city": "ไทเป (Taipei)", "lat": 25.0797, "lon": 121.2342},
    {"code": "YVR", "city": "แวนคูเวอร์ (Vancouver)", "lat": 49.1947, "lon": -123.1792},
    {"code": "LHR", "city": "ลอนดอน (London)", "lat": 51.4700, "lon": -0.4543},
]

WMO_WEATHER_TH: dict[int, tuple[str, str]] = {
    0: ("☀️", "ท้องฟ้าแจ่มใส"),
    1: ("🌤️", "ฟ้าโปร่ง มีเมฆเล็กน้อย"),
    2: ("⛅", "มีเมฆบางส่วน"),
    3: ("☁️", "มีเมฆมาก"),
    45: ("🌫️", "มีหมอก"),
    48: ("🌫️", "มีหมอกลงจัด"),
    51: ("🌦️", "ฝนปรอยๆ เล็กน้อย"),
    53: ("🌦️", "ฝนปรอยปานกลาง"),
    55: ("🌧️", "ฝนปรอยค่อนข้างหนัก"),
    61: ("🌧️", "ฝนตกเล็กน้อย"),
    63: ("🌧️", "ฝนตกปานกลาง"),
    65: ("⛈️", "ฝนตกหนัก"),
    80: ("🌦️", "ฝนตกเป็นหย่อมๆ"),
    81: ("🌧️", "ฝนตกค่อนข้างแรง"),
    82: ("⛈️", "ฝนตกหนักมาก"),
    95: ("⛈️", "พายุฝนฟ้าคะนอง"),
    96: ("⛈️", "พายุฝนฟ้าคะนองและลมแรง"),
    99: ("⛈️", "พายุฝนฟ้าคะนองรุนแรง"),
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def find_nearest_airport(lat: float, lon: float) -> dict[str, Any]:
    best = min(AIRPORT_COORDS, key=lambda a: _haversine_km(lat, lon, a["lat"], a["lon"]))
    dist = round(_haversine_km(lat, lon, best["lat"], best["lon"]))
    return {"code": best["code"], "city": best["city"], "distanceKm": dist}


def reverse_geocode(lat: float, lon: float) -> dict[str, Any]:
    """Convert GPS coordinates to Thai district / city / country via free OpenStreetMap Nominatim."""
    label = f"{lat:.4f}, {lon:.4f}"
    district = ""
    city = ""
    country = ""
    try:
        url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&accept-language=th"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "BosiAssistant/1.0 (https://bosi-assistant.vercel.app)"},
        )
        data = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
        addr = data.get("address") or {}
        district = addr.get("suburb") or addr.get("city_district") or addr.get("town") or addr.get("quarter") or addr.get("village") or ""
        city = addr.get("city") or addr.get("state") or addr.get("province") or addr.get("county") or ""
        country = addr.get("country") or ""
        parts = [p for p in (district, city) if p]
        if parts:
            label = ", ".join(dict.fromkeys(parts))
        elif data.get("display_name"):
            label = str(data["display_name"]).split(",")[0].strip()
    except Exception:
        pass

    airport = find_nearest_airport(lat, lon)
    return {
        "lat": round(lat, 5),
        "lon": round(lon, 5),
        "district": district,
        "city": city,
        "country": country,
        "label": label,
        "nearestAirport": airport,
        "mapsUrl": f"https://www.google.com/maps?q={lat},{lon}",
    }


def fetch_weather(lat: float, lon: float) -> dict[str, Any] | None:
    """Fetch live current weather from free Open-Meteo API."""
    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m&timezone=auto"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "BosiAssistant/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
        cur = data.get("current") or {}
        code = int(cur.get("weather_code", 0))
        icon, desc = WMO_WEATHER_TH.get(code, ("🌤️", "อากาศปกติ"))
        return {
            "tempC": cur.get("temperature_2m"),
            "humidity": cur.get("relative_humidity_2m"),
            "windKmh": cur.get("wind_speed_10m"),
            "code": code,
            "icon": icon,
            "description": desc,
        }
    except Exception:
        return None


def build_nearby_maps_url(query: str, location: dict[str, Any] | None) -> str:
    q = urllib.parse.quote(query.strip())
    if location and location.get("lat") is not None and location.get("lon") is not None:
        return f"https://www.google.com/maps/search/{q}/@{location['lat']},{location['lon']},15z"
    return f"https://www.google.com/maps/search/?api=1&query={q}"
