"""Playwright Browser Agent for Bosi — searches flights, hotels, and restaurants with Approval Gate."""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any
from urllib.parse import quote

from .config import settings
from .memory import BosiMemoryStore

try:
    from playwright.async_api import async_playwright  # type: ignore
except ImportError:  # pragma: no cover
    async_playwright = None


FLIGHT_DESTINATIONS: dict[str, dict[str, Any]] = {
    "แวนคูเวอร์": {"city": "แวนคูเวอร์ (Vancouver)", "code": "YVR", "airline": "Northway Air", "duration": "13 ชม. 45 น.", "basePrice": 24900},
    "vancouver": {"city": "แวนคูเวอร์ (Vancouver)", "code": "YVR", "airline": "Northway Air", "duration": "13 ชม. 45 น.", "basePrice": 24900},
    "โตเกียว": {"city": "โตเกียว (Narita)", "code": "NRT", "airline": "SiamSky Air", "duration": "6 ชม. 10 น.", "basePrice": 11800},
    "ญี่ปุ่น": {"city": "โตเกียว (Narita)", "code": "NRT", "airline": "SiamSky Air", "duration": "6 ชม. 10 น.", "basePrice": 11800},
    "tokyo": {"city": "โตเกียว (Narita)", "code": "NRT", "airline": "SiamSky Air", "duration": "6 ชม. 10 น.", "basePrice": 11800},
    "เชียงใหม่": {"city": "เชียงใหม่ (Chiang Mai)", "code": "CNX", "airline": "SiamSky Air", "duration": "1 ชม. 15 น.", "basePrice": 1490},
    "ภูเก็ต": {"city": "ภูเก็ต (Phuket)", "code": "HKT", "airline": "SiamSky Air", "duration": "1 ชม. 25 น.", "basePrice": 1650},
    "สิงคโปร์": {"city": "สิงคโปร์ (Changi)", "code": "SIN", "airline": "Northway Air", "duration": "2 ชม. 25 น.", "basePrice": 4350},
    "โซล": {"city": "โซล (Incheon)", "code": "ICN", "airline": "Northway Air", "duration": "5 ชม. 20 น.", "basePrice": 9800},
    "เกาหลี": {"city": "โซล (Incheon)", "code": "ICN", "airline": "Northway Air", "duration": "5 ชม. 20 น.", "basePrice": 9800},
    "ลอนดอน": {"city": "ลอนดอน (Heathrow)", "code": "LHR", "airline": "Northway Air", "duration": "12 ชม. 30 น.", "basePrice": 27400},
}


class BosiBrowserAgent:
    """Executes search workflows and enforces a Human-in-the-loop payment approval gate."""

    def __init__(self, store: BosiMemoryStore) -> None:
        self.store = store
        self.pending_booking: dict[str, Any] | None = None

    def detect_destination(self, text: str) -> dict[str, Any]:
        lower = text.lower()
        for key, info in FLIGHT_DESTINATIONS.items():
            if key in lower:
                return info
        m = re.search(r"ไป([ก-๙a-zA-Z]+)", text)
        if m and len(m.group(1)) >= 2:
            city = re.sub(r"(เช้า|เย็น|วัน|พรุ่งนี้|ศุกร์|เสาร์|อาทิตย์|จันทร์).*", "", m.group(1))
            if len(city) >= 2:
                return {
                    "city": city,
                    "code": city[:3].upper(),
                    "airline": "Northway Air",
                    "duration": "3 ชม. 20 น.",
                    "basePrice": 6900,
                }
        return FLIGHT_DESTINATIONS["แวนคูเวอร์"]

    def detect_day_label(self, text: str) -> str:
        for d in ["วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัส", "วันศุกร์", "วันเสาร์", "วันอาทิตย์", "พรุ่งนี้", "ศุกร์", "เสาร์", "อาทิตย์"]:
            if d in text:
                return d if (d.startswith("วัน") or d == "พรุ่งนี้") else f"วัน{d}"
        return "วันศุกร์นี้"

    async def _try_live_playwright_check(self, url: str) -> str | None:
        """Optionally launches real Chromium via Playwright when BOSI_LIVE_SCRAPE=true."""
        if not settings.browser_live_scrape or async_playwright is None:
            return None
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=settings.browser_headless)
                page = await browser.new_page()
                await page.goto(url, timeout=12000, wait_until="domcontentloaded")
                title = await page.title()
                await browser.close()
                return title
        except Exception:
            return None

    async def search_flights(self, query: str) -> dict[str, Any]:
        prefs = self.store.get_preferences()
        dest = self.detect_destination(query)
        day_label = self.detect_day_label(query)

        wants_window = (
            "หน้าต่าง" in query
            or "window" in query.lower()
            or (prefs.get("seat_preference") == "window" and "ทางเดิน" not in query)
        )
        seat_type = "window" if wants_window else "aisle"
        seat_code = "14A" if seat_type == "window" else "14C"
        seat_label_th = "ริมหน้าต่าง" if seat_type == "window" else "ริมทางเดิน"

        live_url = f"https://www.google.com/travel/flights?q=Flights%20from%20BKK%20to%20{quote(dest['code'])}"
        live_title = await self._try_live_playwright_check(live_url)

        flights = [
            {"id": "NW204", "airline": dest["airline"], "depart": "08:15", "arrive": "14:25", "nonstop": True, "price": dest["basePrice"], "recommended": True},
            {"id": "NW218", "airline": dest["airline"], "depart": "10:40", "arrive": "16:50", "nonstop": True, "price": dest["basePrice"] + 1850, "recommended": False},
            {"id": "CX702", "airline": "Pacific Connect", "depart": "06:50", "arrive": "16:15", "nonstop": False, "price": dest["basePrice"] - 1200, "recommended": False},
        ]

        draft = {
            "draftId": "dr_" + uuid.uuid4().hex[:6],
            "type": "flight",
            "title": f"เที่ยวบิน BKK → {dest['code']} ({dest['city']})",
            "airline": dest["airline"],
            "flightNo": flights[0]["id"],
            "date": f"{day_label} ช่วงเช้า",
            "depart": flights[0]["depart"],
            "duration": dest["duration"],
            "destCode": dest["code"],
            "destCity": dest["city"],
            "selectedFlightIdx": 0,
            "flights": flights,
            "seat": seat_code,
            "seatType": seat_type,
            "seatLabelTh": seat_label_th,
            "price": flights[0]["price"],
            "middleSeatDiscount": 650,
            "liveUrl": live_url,
            "livePageTitle": live_title,
            "requiresApproval": True,
        }
        self.pending_booking = draft
        return draft

    async def search_hotels(self, query: str) -> dict[str, Any]:
        city_match = re.search(r"(เชียงใหม่|ภูเก็ต|พัทยา|โตเกียว|แวนคูเวอร์|หัวหิน|กรุงเทพ|กระบี่)", query)
        city = city_match.group(1) if city_match else "เชียงใหม่"
        nights_match = re.search(r"(\d+)\s*คืน", query)
        nights = int(nights_match.group(1)) if nights_match else 2

        hotels = [
            {"name": f"Lanna Breeze Boutique {city}", "rating": "4.8 ★", "room": "Deluxe King • รวมอาหารเช้า", "pricePerNight": 2150},
            {"name": f"The Horizon View {city}", "rating": "4.6 ★", "room": "Studio Suite • วิวเมือง", "pricePerNight": 1790},
        ]
        draft = {
            "draftId": "dr_" + uuid.uuid4().hex[:6],
            "type": "hotel",
            "title": f"โรงแรม {hotels[0]['name']}",
            "city": city,
            "nights": nights,
            "selectedIdx": 0,
            "hotels": hotels,
            "date": f"ศุกร์นี้ ({nights} คืน)",
            "price": hotels[0]["pricePerNight"] * nights,
            "requiresApproval": True,
        }
        self.pending_booking = draft
        return draft

    async def search_restaurants(self, query: str) -> dict[str, Any]:
        guests_match = re.search(r"(\d+)\s*(คน|ที่)", query)
        guests = int(guests_match.group(1)) if guests_match else 2
        is_jp = "ญี่ปุ่น" in query or "ซูชิ" in query or "โอมากาเสะ" in query
        restaurant = "Kurokawa Izakaya (ทองหล่อ)" if is_jp else "Baan Rim Nam Bistro"
        draft = {
            "draftId": "dr_" + uuid.uuid4().hex[:6],
            "type": "restaurant",
            "title": f"จองโต๊ะ {restaurant}",
            "restaurant": restaurant,
            "guests": guests,
            "date": "วันนี้ เวลา 19:00 น.",
            "price": 0,
            "requiresApproval": True,
        }
        self.pending_booking = draft
        return draft

    def approve_pending(self, seat: str | None = None, selected_idx: int | None = None) -> dict[str, Any] | None:
        if not self.pending_booking:
            return None
        draft = dict(self.pending_booking)
        if draft["type"] == "flight":
            if selected_idx is not None and 0 <= selected_idx < len(draft["flights"]):
                f = draft["flights"][selected_idx]
                draft["selectedFlightIdx"] = selected_idx
                draft["flightNo"] = f["id"]
                draft["airline"] = f["airline"]
                draft["depart"] = f["depart"]
                draft["price"] = f["price"]
            if seat:
                draft["seat"] = seat
                col = seat[-1].upper()
                base = draft["flights"][draft["selectedFlightIdx"]]["price"]
                draft["price"] = base - 650 if col in ("B", "E") else base
                draft["seatType"] = "window" if col in ("A", "F") else "aisle"
        elif draft["type"] == "hotel" and selected_idx is not None:
            if 0 <= selected_idx < len(draft["hotels"]):
                h = draft["hotels"][selected_idx]
                draft["selectedIdx"] = selected_idx
                draft["title"] = f"โรงแรม {h['name']}"
                draft["price"] = h["pricePerNight"] * draft["nights"]

        saved = self.store.save_booking(draft)
        self.pending_booking = None
        return saved

    def cancel_pending(self) -> bool:
        if not self.pending_booking:
            return False
        self.pending_booking = None
        return True

    def generate_ics(self, ref_code: str) -> str | None:
        booking = self.store.get_booking(ref_code)
        if not booking:
            return None
        prefs = self.store.get_preferences()
        now = datetime.now()
        stamp = now.strftime("%Y%m%dT090000Z")
        end_stamp = now.strftime("%Y%m%dT110000Z")
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Bosi Thai Assistant//TH",
            "BEGIN:VEVENT",
            f"UID:{booking['refCode']}@bosi.local",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{stamp}",
            f"DTEND:{end_stamp}",
            f"SUMMARY:{booking['title']} ({booking['refCode']})",
            f"DESCRIPTION:จองโดย Bosi Thai Assistant สำหรับ {prefs.get('user_name', 'เจ้าของบ้าน')}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        return "\r\n".join(lines)
