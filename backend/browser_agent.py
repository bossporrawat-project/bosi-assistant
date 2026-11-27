"""Real-route Browser Agent for Bosi — searches real flights, hotels, and restaurants for ANY destination with pre-filled live booking links + Approval Gate."""
from __future__ import annotations

import re
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from .config import settings
from .memory import BosiMemoryStore

try:
    from playwright.async_api import async_playwright  # type: ignore
except ImportError:  # pragma: no cover
    async_playwright = None

BKK_TZ = timezone(timedelta(hours=7))

# 50+ popular domestic & international destinations with real IATA codes & real airlines
AIRPORT_CATALOG: dict[str, dict[str, Any]] = {
    # Thailand Domestic
    "กรุงเทพ": {"city": "กรุงเทพฯ (Bangkok)", "code": "BKK", "airlines": ["Thai Airways", "Bangkok Airways", "Thai AirAsia"], "duration": "1 ชม. 15 น.", "basePrice": 1450},
    "bangkok": {"city": "กรุงเทพฯ (Bangkok)", "code": "BKK", "airlines": ["Thai Airways", "Bangkok Airways", "Thai AirAsia"], "duration": "1 ชม. 15 น.", "basePrice": 1450},
    "เชียงใหม่": {"city": "เชียงใหม่ (Chiang Mai)", "code": "CNX", "airlines": ["Thai AirAsia", "Thai Vietjet", "Thai Airways"], "duration": "1 ชม. 15 น.", "basePrice": 1390},
    "chiang mai": {"city": "เชียงใหม่ (Chiang Mai)", "code": "CNX", "airlines": ["Thai AirAsia", "Thai Vietjet", "Thai Airways"], "duration": "1 ชม. 15 น.", "basePrice": 1390},
    "เชียงราย": {"city": "เชียงราย (Chiang Rai)", "code": "CEI", "airlines": ["Thai AirAsia", "Thai Vietjet", "Nok Air"], "duration": "1 ชม. 20 น.", "basePrice": 1450},
    "ภูเก็ต": {"city": "ภูเก็ต (Phuket)", "code": "HKT", "airlines": ["Thai AirAsia", "Bangkok Airways", "Thai Airways"], "duration": "1 ชม. 25 น.", "basePrice": 1590},
    "phuket": {"city": "ภูเก็ต (Phuket)", "code": "HKT", "airlines": ["Thai AirAsia", "Bangkok Airways", "Thai Airways"], "duration": "1 ชม. 25 น.", "basePrice": 1590},
    "กระบี่": {"city": "กระบี่ (Krabi)", "code": "KBV", "airlines": ["Thai AirAsia", "Bangkok Airways", "Thai Vietjet"], "duration": "1 ชม. 20 น.", "basePrice": 1490},
    "หาดใหญ่": {"city": "หาดใหญ่ (Hat Yai)", "code": "HDY", "airlines": ["Thai AirAsia", "Thai Lion Air", "Nok Air"], "duration": "1 ชม. 30 น.", "basePrice": 1350},
    "สมุย": {"city": "เกาะสมุย (Samui)", "code": "USM", "airlines": ["Bangkok Airways"], "duration": "1 ชม. 10 น.", "basePrice": 3990},
    "ขอนแก่น": {"city": "ขอนแก่น (Khon Kaen)", "code": "KKC", "airlines": ["Thai AirAsia", "Thai Vietjet", "Thai Airways"], "duration": "1 ชม. 00 น.", "basePrice": 1190},
    "อุดรธานี": {"city": "อุดรธานี (Udon Thani)", "code": "UTH", "airlines": ["Thai AirAsia", "Nok Air", "Thai Lion Air"], "duration": "1 ชม. 05 น.", "basePrice": 1190},
    "อุดร": {"city": "อุดรธานี (Udon Thani)", "code": "UTH", "airlines": ["Thai AirAsia", "Nok Air", "Thai Lion Air"], "duration": "1 ชม. 05 น.", "basePrice": 1190},
    "อุบล": {"city": "อุบลราชธานี (Ubon Ratchathani)", "code": "UBP", "airlines": ["Thai AirAsia", "Nok Air", "Thai Vietjet"], "duration": "1 ชม. 10 น.", "basePrice": 1250},
    "น่าน": {"city": "น่าน (Nan)", "code": "NNT", "airlines": ["Thai AirAsia", "Nok Air"], "duration": "1 ชม. 15 น.", "basePrice": 1390},
    "พิษณุโลก": {"city": "พิษณุโลก (Phitsanulok)", "code": "PHS", "airlines": ["Thai AirAsia", "Nok Air"], "duration": "55 น.", "basePrice": 1150},
    "สุราษฎร์": {"city": "สุราษฎร์ธานี (Surat Thani)", "code": "URT", "airlines": ["Thai AirAsia", "Thai Lion Air"], "duration": "1 ชม. 15 น.", "basePrice": 1290},
    # Asia
    "โตเกียว": {"city": "โตเกียว (Tokyo Narita)", "code": "NRT", "airlines": ["ZIPAIR", "Thai AirAsia X", "Thai Airways"], "duration": "6 ชม. 10 น.", "basePrice": 9800},
    "tokyo": {"city": "โตเกียว (Tokyo Narita)", "code": "NRT", "airlines": ["ZIPAIR", "Thai AirAsia X", "Thai Airways"], "duration": "6 ชม. 10 น.", "basePrice": 9800},
    "ญี่ปุ่น": {"city": "โตเกียว (Tokyo Narita)", "code": "NRT", "airlines": ["ZIPAIR", "Thai AirAsia X", "Thai Airways"], "duration": "6 ชม. 10 น.", "basePrice": 9800},
    "โอซาก้า": {"city": "โอซาก้า (Osaka Kansai)", "code": "KIX", "airlines": ["Thai AirAsia X", "Peach / JAL", "Thai Airways"], "duration": "5 ชม. 45 น.", "basePrice": 9400},
    "osaka": {"city": "โอซาก้า (Osaka Kansai)", "code": "KIX", "airlines": ["Thai AirAsia X", "JAL", "Thai Airways"], "duration": "5 ชม. 45 น.", "basePrice": 9400},
    "ฟุกุโอกะ": {"city": "ฟุกุโอกะ (Fukuoka)", "code": "FUK", "airlines": ["Thai Vietjet", "Thai AirAsia", "Thai Airways"], "duration": "5 ชม. 20 น.", "basePrice": 8900},
    "ซัปโปโร": {"city": "ซัปโปโร (Sapporo CTS)", "code": "CTS", "airlines": ["Thai AirAsia X", "Thai Airways"], "duration": "6 ชม. 45 น.", "basePrice": 12900},
    "โซล": {"city": "โซล (Seoul Incheon)", "code": "ICN", "airlines": ["Jeju Air", "T'way Air", "Korean Air"], "duration": "5 ชม. 25 น.", "basePrice": 7900},
    "เกาหลี": {"city": "โซล (Seoul Incheon)", "code": "ICN", "airlines": ["Jeju Air", "T'way Air", "Korean Air"], "duration": "5 ชม. 25 น.", "basePrice": 7900},
    "seoul": {"city": "โซล (Seoul Incheon)", "code": "ICN", "airlines": ["Jeju Air", "T'way Air", "Korean Air"], "duration": "5 ชม. 25 น.", "basePrice": 7900},
    "ปูซาน": {"city": "ปูซาน (Busan)", "code": "PUS", "airlines": ["Air Busan", "Jeju Air", "Korean Air"], "duration": "5 ชม. 15 น.", "basePrice": 8200},
    "ไทเป": {"city": "ไทเป (Taipei Taoyuan)", "code": "TPE", "airlines": ["Thai Lion Air", "EVA Air", "STARLUX"], "duration": "3 ชม. 45 น.", "basePrice": 5800},
    "ไต้หวัน": {"city": "ไทเป (Taipei Taoyuan)", "code": "TPE", "airlines": ["Thai Lion Air", "EVA Air", "STARLUX"], "duration": "3 ชม. 45 น.", "basePrice": 5800},
    "ฮ่องกง": {"city": "ฮ่องกง (Hong Kong)", "code": "HKG", "airlines": ["HK Express", "Cathay Pacific", "Thai Airways"], "duration": "2 ชม. 45 น.", "basePrice": 4900},
    "hong kong": {"city": "ฮ่องกง (Hong Kong)", "code": "HKG", "airlines": ["HK Express", "Cathay Pacific", "Thai Airways"], "duration": "2 ชม. 45 น.", "basePrice": 4900},
    "มาเก๊า": {"city": "มาเก๊า (Macau)", "code": "MFM", "airlines": ["Thai AirAsia", "Air Macau"], "duration": "2 ชม. 40 น.", "basePrice": 4200},
    "สิงคโปร์": {"city": "สิงคโปร์ (Singapore Changi)", "code": "SIN", "airlines": ["Scoot", "Thai AirAsia", "Singapore Airlines"], "duration": "2 ชม. 25 น.", "basePrice": 3950},
    "singapore": {"city": "สิงคโปร์ (Singapore Changi)", "code": "SIN", "airlines": ["Scoot", "Thai AirAsia", "Singapore Airlines"], "duration": "2 ชม. 25 น.", "basePrice": 3950},
    "กัวลาลัมเปอร์": {"city": "กัวลาลัมเปอร์ (Kuala Lumpur)", "code": "KUL", "airlines": ["AirAsia", "Batik Air", "Malaysia Airlines"], "duration": "2 ชม. 15 น.", "basePrice": 2850},
    "บาหลี": {"city": "บาหลี (Denpasar Bali)", "code": "DPS", "airlines": ["Thai AirAsia", "Thai Lion Air", "Garuda Indonesia"], "duration": "4 ชม. 20 น.", "basePrice": 5600},
    "ฮานอย": {"city": "ฮานอย (Hanoi)", "code": "HAN", "airlines": ["Thai AirAsia", "Vietjet Air", "Vietnam Airlines"], "duration": "1 ชม. 55 น.", "basePrice": 3100},
    "โฮจิมินห์": {"city": "โฮจิมินห์ (Ho Chi Minh)", "code": "SGN", "airlines": ["Vietjet Air", "Thai AirAsia", "Vietnam Airlines"], "duration": "1 ชม. 35 น.", "basePrice": 2950},
    "ดานัง": {"city": "ดานัง (Da Nang)", "code": "DAD", "airlines": ["Thai Vietjet", "Thai AirAsia"], "duration": "1 ชม. 40 น.", "basePrice": 3250},
    "เวียดนาม": {"city": "ดานัง (Da Nang)", "code": "DAD", "airlines": ["Thai Vietjet", "Thai AirAsia", "Vietnam Airlines"], "duration": "1 ชม. 40 น.", "basePrice": 3250},
    "เซี่ยงไฮ้": {"city": "เซี่ยงไฮ้ (Shanghai PVG)", "code": "PVG", "airlines": ["Spring Airlines", "China Eastern", "Thai Airways"], "duration": "4 ชม. 25 น.", "basePrice": 6400},
    "ปักกิ่ง": {"city": "ปักกิ่ง (Beijing PEK)", "code": "PEK", "airlines": ["Air China", "Thai Airways", "Hainan Airlines"], "duration": "4 ชม. 50 น.", "basePrice": 7200},
    "จีน": {"city": "เซี่ยงไฮ้ (Shanghai PVG)", "code": "PVG", "airlines": ["Spring Airlines", "China Eastern", "Thai Airways"], "duration": "4 ชม. 25 น.", "basePrice": 6400},
    # North America, Europe, Oceania, Middle East
    "แวนคูเวอร์": {"city": "แวนคูเวอร์ (Vancouver)", "code": "YVR", "airlines": ["Air Canada", "EVA Air", "Cathay Pacific"], "duration": "13 ชม. 45 น.", "basePrice": 24900},
    "vancouver": {"city": "แวนคูเวอร์ (Vancouver)", "code": "YVR", "airlines": ["Air Canada", "EVA Air", "Cathay Pacific"], "duration": "13 ชม. 45 น.", "basePrice": 24900},
    "นิวยอร์ก": {"city": "นิวยอร์ก (New York JFK)", "code": "JFK", "airlines": ["Qatar Airways", "Emirates", "EVA Air"], "duration": "19 ชม. 30 น.", "basePrice": 28900},
    "ลอสแอนเจลิส": {"city": "ลอสแอนเจลิส (Los Angeles LAX)", "code": "LAX", "airlines": ["EVA Air", "Korean Air", "ANA"], "duration": "16 ชม. 40 น.", "basePrice": 24500},
    "ลอนดอน": {"city": "ลอนดอน (London Heathrow)", "code": "LHR", "airlines": ["Thai Airways", "EVA Air", "British Airways"], "duration": "12 ชม. 35 น.", "basePrice": 25900},
    "london": {"city": "ลอนดอน (London Heathrow)", "code": "LHR", "airlines": ["Thai Airways", "EVA Air", "British Airways"], "duration": "12 ชม. 35 น.", "basePrice": 25900},
    "ปารีส": {"city": "ปารีส (Paris CDG)", "code": "CDG", "airlines": ["Thai Airways", "Air France", "Qatar Airways"], "duration": "12 ชม. 20 น.", "basePrice": 25400},
    "paris": {"city": "ปารีส (Paris CDG)", "code": "CDG", "airlines": ["Thai Airways", "Air France", "Qatar Airways"], "duration": "12 ชม. 20 น.", "basePrice": 25400},
    "ซูริก": {"city": "ซูริก (Zurich)", "code": "ZRH", "airlines": ["SWISS", "Thai Airways", "Emirates"], "duration": "11 ชม. 55 น.", "basePrice": 26800},
    "โรม": {"city": "โรม (Rome FCO)", "code": "FCO", "airlines": ["ITA Airways", "Emirates", "Qatar Airways"], "duration": "11 ชม. 45 น.", "basePrice": 24800},
    "ซิดนีย์": {"city": "ซิดนีย์ (Sydney)", "code": "SYD", "airlines": ["Thai Airways", "Qantas", "Jetstar"], "duration": "9 ชม. 15 น.", "basePrice": 15900},
    "เมลเบิร์น": {"city": "เมลเบิร์น (Melbourne)", "code": "MEL", "airlines": ["Thai Airways", "Jetstar", "Singapore Airlines"], "duration": "9 ชม. 10 น.", "basePrice": 14900},
    "ดูไบ": {"city": "ดูไบ (Dubai DXB)", "code": "DXB", "airlines": ["Emirates", "flydubai"], "duration": "6 ชม. 35 น.", "basePrice": 14200},
}

THAI_WEEKDAYS = {
    "จันทร์": 0, "อังคาร": 1, "พุธ": 2, "พฤหัส": 3, "ศุกร์": 4, "เสาร์": 5, "อาทิตย์": 6,
}


class BosiBrowserAgent:
    """Searches real routes & dates with direct live booking URLs (Google Flights, Skyscanner, Trip.com, Agoda, Booking.com) + Approval Gate."""

    def __init__(self, store: BosiMemoryStore) -> None:
        self.store = store
        self.pending_booking: dict[str, Any] | None = None

    def _resolve_city(self, text: str) -> dict[str, Any] | None:
        lower = text.strip().lower()
        for info in AIRPORT_CATALOG.values():
            if info["code"].lower() == lower:
                return info
        for key in sorted(AIRPORT_CATALOG.keys(), key=len, reverse=True):
            if key in lower:
                return AIRPORT_CATALOG[key]
        return None

    def _clean_custom_city(self, raw: str) -> str:
        s = re.sub(
            r"(\s+\d.*$|เช้า.*|บ่าย.*|เย็น.*|ดึก.*|วัน.*|พรุ่งนี้.*|มะรืน.*|อาทิตย์หน้า.*|สัปดาห์หน้า.*|เดือนหน้า.*|ขอ.*|ริม.*|บินตรง.*|ราคา.*|ให้หน่อย.*|หน่อย.*|ครับ.*|ค่ะ.*)",
            "",
            raw,
        )
        return s.strip()

    def parse_route(self, text: str, location: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        origin = AIRPORT_CATALOG["กรุงเทพ"]
        if location and location.get("nearestAirport") and location["nearestAirport"].get("code"):
            na = location["nearestAirport"]
            origin = {"city": na.get("city", na["code"]), "code": na["code"], "airlines": ["Thai Airways", "Thai AirAsia"], "duration": "1 ชม. 15 น.", "basePrice": 1450}
        # Check explicit "จาก X ไป Y"
        m_route = re.search(r"จาก\s*([ก-๙a-zA-Z\s]+?)\s*ไป\s*([ก-๙a-zA-Z0-9\-\s/]+)", text)
        if m_route:
            o_raw = m_route.group(1).strip()
            d_raw = m_route.group(2).strip()
            o_found = self._resolve_city(o_raw)
            if o_found:
                origin = o_found
            d_found = self._resolve_city(d_raw)
            if d_found:
                return origin, d_found
            clean_d = self._clean_custom_city(d_raw)
            if len(clean_d) >= 2:
                return origin, {
                    "city": clean_d,
                    "code": clean_d[:3].upper() if clean_d.isascii() else clean_d,
                    "airlines": ["Thai Airways", "AirAsia", "Emirates"],
                    "duration": "ตรวจสอบบนเว็บจริง",
                    "basePrice": 8900,
                }

        # Check single destination after "ไป"
        m_to = re.search(r"(?:บินไป|ไป)\s*([ก-๙a-zA-Z0-9\-\s/]{2,45})", text)
        if m_to:
            d_raw = m_to.group(1).strip()
            found = self._resolve_city(d_raw)
            if found:
                return origin, found
            clean_d = self._clean_custom_city(d_raw)
            if len(clean_d) >= 2:
                return origin, {
                    "city": clean_d,
                    "code": clean_d[:3].upper() if clean_d.isascii() else clean_d,
                    "airlines": ["Thai Airways", "AirAsia", "Singapore Airlines"],
                    "duration": "ตรวจสอบเวลาจริง",
                    "basePrice": 8500,
                }

        found_any = self._resolve_city(text)
        if found_any and found_any["code"] != origin["code"]:
            return origin, found_any
        return origin, AIRPORT_CATALOG["แวนคูเวอร์"]

    def parse_travel_date(self, text: str, date_iso_override: str | None = None) -> tuple[datetime, str]:
        now = datetime.now(BKK_TZ)
        th_months_full = [
            "", "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
            "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.",
        ]

        def fmt_th(dt: datetime, prefix: str = "") -> str:
            day_names = ["จันทร์", "อังคาร", "พุธ", "พฤหัส", "ศุกร์", "เสาร์", "อาทิตย์"]
            wd_th = day_names[dt.weekday()]
            label = f"วัน{wd_th}ที่ {dt.day} {th_months_full[dt.month]} {dt.year + 543}"
            return f"{prefix} ({label})" if prefix else label

        # 0. Explicit ISO override (e.g., from Date Picker UI)
        if date_iso_override:
            try:
                dt = datetime.strptime(date_iso_override.strip(), "%Y-%m-%d").replace(tzinfo=BKK_TZ)
                return dt, fmt_th(dt)
            except ValueError:
                pass

        # 1. Explicit YYYY-MM-DD in text
        m_iso = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", text)
        if m_iso:
            try:
                dt = datetime(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)), tzinfo=BKK_TZ)
                return dt, fmt_th(dt)
            except ValueError:
                pass

        # 2. DD/MM or DD/MM/YYYY (supports both CE 2026 and BE 2569)
        m_slash = re.search(r"\b(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{2,4}))?\b", text)
        if m_slash:
            d_num, m_num = int(m_slash.group(1)), int(m_slash.group(2))
            y_raw = m_slash.group(3)
            if 1 <= m_num <= 12 and 1 <= d_num <= 31:
                if y_raw:
                    y_num = int(y_raw)
                    if y_num < 100:
                        y_num = (2500 + y_num - 543) if y_num >= 60 else (2000 + y_num)
                    elif y_num > 2400:
                        y_num -= 543
                else:
                    y_num = now.year
                try:
                    dt = datetime(y_num, m_num, d_num, tzinfo=BKK_TZ)
                    if not y_raw and dt.date() < now.date():
                        dt = datetime(y_num + 1, m_num, d_num, tzinfo=BKK_TZ)
                    return dt, fmt_th(dt)
                except ValueError:
                    pass

        # 3. Thai or English Month Name (e.g. "20 ธันวา", "15 ม.ค.", "5 มกราคม 69", "20 dec")
        month_map = {
            "มกราคม": 1, "มกรา": 1, "ม.ค.": 1, "มค": 1, "january": 1, "jan": 1,
            "กุมภาพันธ์": 2, "กุมภา": 2, "ก.พ.": 2, "กพ": 2, "february": 2, "feb": 2,
            "มีนาคม": 3, "มีนา": 3, "มี.ค.": 3, "มีค": 3, "march": 3, "mar": 3,
            "เมษายน": 4, "เมษา": 4, "เม.ย.": 4, "เมย": 4, "april": 4, "apr": 4,
            "พฤษภาคม": 5, "พฤษภา": 5, "พ.ค.": 5, "พค": 5, "may": 5,
            "มิถุนายน": 6, "มิถุนา": 6, "มิ.ย.": 6, "มิย": 6, "june": 6, "jun": 6,
            "กรกฎาคม": 7, "กรกฎา": 7, "ก.ค.": 7, "กค": 7, "july": 7, "jul": 7,
            "สิงหาคม": 8, "สิงหา": 8, "ส.ค.": 8, "สค": 8, "august": 8, "aug": 8,
            "กันยายน": 9, "กันยา": 9, "ก.ย.": 9, "กย": 9, "september": 9, "sep": 9, "sept": 9,
            "ตุลาคม": 10, "ตุลา": 10, "ต.ค.": 10, "ตค": 10, "october": 10, "oct": 10,
            "พฤศจิกายน": 11, "พฤศจิกา": 11, "พ.ย.": 11, "พย": 11, "november": 11, "nov": 11,
            "ธันวาคม": 12, "ธันวา": 12, "ธ.ค.": 12, "ธค": 12, "december": 12, "dec": 12,
        }
        month_pattern = "|".join(re.escape(k) for k in sorted(month_map.keys(), key=len, reverse=True))
        m_th = re.search(rf"(?:วันที่\s*)?(\d{{1,2}})\s*({month_pattern})(?:\s*(\d{{2,4}}))?", text, re.I)
        if m_th:
            d_num = int(m_th.group(1))
            m_num = month_map[m_th.group(2).lower()]
            y_raw = m_th.group(3)
            y_num = now.year
            if y_raw:
                y_num = int(y_raw)
                if y_num < 100:
                    y_num = (2500 + y_num - 543) if y_num >= 60 else (2000 + y_num)
                elif y_num > 2400:
                    y_num -= 543
            try:
                dt = datetime(y_num, m_num, d_num, tzinfo=BKK_TZ)
                if not y_raw and dt.date() < now.date():
                    dt = datetime(y_num + 1, m_num, d_num, tzinfo=BKK_TZ)
                return dt, fmt_th(dt)
            except ValueError:
                pass

        # 4. Relative Thai expressions
        if "วันนี้" in text:
            return now, fmt_th(now, "วันนี้")
        if "พรุ่งนี้" in text:
            dt = now + timedelta(days=1)
            return dt, fmt_th(dt, "พรุ่งนี้")
        if "มะรืน" in text:
            dt = now + timedelta(days=2)
            return dt, fmt_th(dt, "มะรืน")
        m_in = re.search(r"อีก\s*(\d{1,2})\s*วัน", text)
        if m_in:
            dt = now + timedelta(days=int(m_in.group(1)))
            return dt, fmt_th(dt)
        if "เดือนหน้า" in text:
            dt = now + timedelta(days=30)
            return dt, fmt_th(dt)

        # 5. Thai weekdays (with optional "หน้า" = next week)
        for th_day, wd in THAI_WEEKDAYS.items():
            if th_day in text:
                delta = (wd - now.weekday()) % 7
                if delta == 0:
                    delta = 7
                if f"{th_day}หน้า" in text or "อาทิตย์หน้า" in text or "สัปดาห์หน้า" in text:
                    if delta < 7:
                        delta += 7
                dt = now + timedelta(days=delta)
                return dt, fmt_th(dt)

        if "อาทิตย์หน้า" in text or "สัปดาห์หน้า" in text:
            dt = now + timedelta(days=7)
            return dt, fmt_th(dt)

        # 6. Explicit date number without month ("วันที่ 15")
        m_day = re.search(r"วันที่\s*(\d{1,2})", text)
        if m_day:
            day_num = max(1, min(31, int(m_day.group(1))))
            for add_m in (0, 1):
                y = now.year + ((now.month - 1 + add_m) // 12)
                m = ((now.month - 1 + add_m) % 12) + 1
                try:
                    dt = datetime(y, m, day_num, tzinfo=BKK_TZ)
                    if dt.date() >= now.date():
                        return dt, fmt_th(dt)
                except ValueError:
                    continue

        # Default: next Friday
        delta = (4 - now.weekday()) % 7 or 7
        dt = now + timedelta(days=delta)
        return dt, fmt_th(dt)

    async def _try_live_playwright_check(self, url: str) -> str | None:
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

    def _fetch_live_google_flights(self, orig_code: str, dest_code_or_city: str, date_iso: str) -> list[dict[str, Any]]:
        """Fetch real live one-way flight prices in THB directly from Google Flights."""
        import html as htmllib
        import urllib.request

        q = urllib.parse.quote(f"One way flights from {orig_code} to {dest_code_or_city} on {date_iso}")
        url = f"https://www.google.com/travel/flights?q={q}&curr=THB&hl=th"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
        }
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=9).read().decode("utf-8", errors="ignore")
        except Exception:
            return []

        raw_labels = re.findall(r'aria-label="([^"]*บาทไทย[^"]*ออกเดินทางจาก[^"]*)"', body)
        flights: list[dict[str, Any]] = []
        seen: set[tuple[str, str, int]] = set()
        for raw in raw_labels:
            txt = htmllib.unescape(raw)
            pm = re.search(r"(\d[\d,]*)\s*บาทไทย", txt)
            am = re.search(r"กับ\s+(.+?)\s+ออกเดินทางจาก", txt)
            times = re.findall(r"เวลา\s*(\d{1,2}:\d{2})\s*น\.", txt)
            dm = re.search(r"ระยะเวลารวม\s*([^ก-ฮ\d]*\d+\s*ชม\.(?:\s*\d+\s*นาที)?|\d+\s*นาที)", txt)
            if not (pm and am and times):
                continue
            price = int(pm.group(1).replace(",", ""))
            airline = am.group(1).strip()
            depart = times[0]
            arrive = times[1] if len(times) > 1 else ""
            nonstop = "เที่ยวบินตรง" in txt
            stops_m = re.search(r"แวะพัก\s*(\d+)\s*ครั้ง", txt)
            stops_label = "บินตรง" if nonstop else (f"แวะพัก {stops_m.group(1)} ครั้ง" if stops_m else "ต่อเครื่อง")
            duration = dm.group(1).strip() if dm else ""
            key = (airline, depart, price)
            if key in seen or price <= 0:
                continue
            seen.add(key)
            flights.append({
                "id": f"{orig_code}→{dest_code_or_city} {depart}",
                "airline": airline,
                "depart": depart,
                "arrive": arrive,
                "nonstop": nonstop,
                "stopsLabel": stops_label,
                "duration": duration,
                "price": price,
                "recommended": False,
                "live": True,
            })

        # Sort by cheapest price first (breaking ties with nonstop first)
        flights.sort(key=lambda f: (f["price"], 0 if f["nonstop"] else 1))
        if flights:
            nonstops = [f for f in flights if f["nonstop"]]
            if nonstops:
                nonstops[0]["recommended"] = True
            else:
                flights[0]["recommended"] = True
        return flights[:6]

    async def search_flights(
        self,
        query: str,
        location: dict[str, Any] | None = None,
        date_iso_override: str | None = None,
        origin_override: str | None = None,
        dest_override: str | None = None,
    ) -> dict[str, Any]:
        prefs = self.store.get_preferences()
        if origin_override and dest_override:
            origin = self._resolve_city(origin_override) or {"city": origin_override, "code": origin_override, "airlines": ["Thai Airways"], "duration": "", "basePrice": 4500}
            dest = self._resolve_city(dest_override) or {"city": dest_override, "code": dest_override, "airlines": ["Thai Airways"], "duration": "", "basePrice": 6900}
        else:
            origin, dest = self.parse_route(query, location=location)
        travel_dt, date_label = self.parse_travel_date(query, date_iso_override=date_iso_override)
        date_iso = travel_dt.strftime("%Y-%m-%d")
        yymmdd = travel_dt.strftime("%y%m%d")
        dd_mm_yyyy = travel_dt.strftime("%d-%m-%Y")

        wants_window = (
            "หน้าต่าง" in query
            or "window" in query.lower()
            or (prefs.get("seat_preference") == "window" and "ทางเดิน" not in query)
        )
        seat_type = "window" if wants_window else "aisle"
        seat_code = "14A" if seat_type == "window" else "14C"
        seat_label_th = "ริมหน้าต่าง" if seat_type == "window" else "ริมทางเดิน"

        orig_code = origin["code"]
        dest_code = dest["code"]
        dest_q = urllib.parse.quote(dest_code if dest_code.isascii() else dest["city"])
        orig_q = urllib.parse.quote(orig_code)

        # REAL pre-filled live flight booking URLs
        live_links = {
            "googleFlights": f"https://www.google.com/travel/flights?q=One+way+flights+from+{orig_q}+to+{dest_q}+on+{date_iso}&curr=THB&hl=th",
            "skyscanner": (
                f"https://www.skyscanner.co.th/transport/flights/{orig_code.lower()}/{dest_code.lower()}/{yymmdd}/"
                if dest_code.isascii() and len(dest_code) == 3
                else f"https://www.skyscanner.co.th/flights-to/{dest_q}"
            ),
            "tripcom": (
                f"https://th.trip.com/flights/showfarefirst?dcity={orig_code}&acity={dest_code}&ddate={date_iso}&triptype=ow"
                if dest_code.isascii() and len(dest_code) == 3
                else "https://th.trip.com/flights/?locale=th-TH"
            ),
            "traveloka": (
                f"https://www.traveloka.com/th-th/flight/fullsearch?ap={orig_code}.{dest_code}&dt={dd_mm_yyyy}.NA&ps=1.0.0&sc=ECONOMY"
                if dest_code.isascii() and len(dest_code) == 3
                else "https://www.traveloka.com/th-th/flight"
            ),
        }

        # Fetch ACTUAL LIVE PRICES from Google Flights!
        dest_lookup = dest_code if (dest_code.isascii() and len(dest_code) == 3) else dest["city"]
        live_flights = self._fetch_live_google_flights(orig_code, dest_lookup, date_iso)
        is_live_price = len(live_flights) > 0

        if is_live_price:
            flights = live_flights
            selected_idx = next((i for i, f in enumerate(flights) if f.get("recommended")), 0)
            best_f = flights[selected_idx]
            best_duration = best_f.get("duration") or dest["duration"]
        else:
            airlines = dest.get("airlines") or ["Thai Airways", "Thai AirAsia", "Singapore Airlines"]
            a1 = airlines[0]
            a2 = airlines[1] if len(airlines) > 1 else airlines[0]
            a3 = airlines[2] if len(airlines) > 2 else airlines[0]
            base_price = int(dest.get("basePrice", 6900))
            flights = [
                {"id": f"{orig_code}-{dest_code} #1", "airline": a1, "depart": "08:15", "arrive": "", "nonstop": True, "stopsLabel": "บินตรง", "duration": dest["duration"], "price": base_price, "recommended": True, "live": False},
                {"id": f"{orig_code}-{dest_code} #2", "airline": a2, "depart": "10:40", "arrive": "", "nonstop": True, "stopsLabel": "บินตรง", "duration": dest["duration"], "price": base_price + 1150, "recommended": False, "live": False},
                {"id": f"{orig_code}-{dest_code} #3", "airline": a3, "depart": "14:20", "arrive": "", "nonstop": False, "stopsLabel": "แวะพัก 1 ครั้ง", "duration": dest["duration"], "price": max(990, base_price - 750), "recommended": False, "live": False},
            ]
            selected_idx = 0
            best_f = flights[0]
            best_duration = dest["duration"]

        draft = {
            "draftId": "dr_" + uuid.uuid4().hex[:6],
            "type": "flight",
            "title": f"เที่ยวบิน {orig_code} → {dest_code} ({dest['city']})",
            "originCode": orig_code,
            "originCity": origin["city"],
            "airline": best_f["airline"],
            "flightNo": best_f["id"],
            "date": date_label,
            "dateIso": date_iso,
            "depart": best_f["depart"],
            "arrive": best_f.get("arrive", ""),
            "duration": best_duration,
            "destCode": dest_code,
            "destCity": dest["city"],
            "selectedFlightIdx": selected_idx,
            "flights": flights,
            "seat": seat_code,
            "seatType": seat_type,
            "seatLabelTh": seat_label_th,
            "price": best_f["price"],
            "isLivePrice": is_live_price,
            "priceSource": "Google Flights (ราคาจริงสดๆ)" if is_live_price else "ราคาประมาณการ (กดปุ่ม Google Flights เพื่อดูราคาสด)",
            "middleSeatDiscount": 650,
            "liveUrl": live_links["googleFlights"],
            "liveLinks": live_links,
            "requiresApproval": True,
        }
        self.pending_booking = draft
        return draft

    def _fetch_live_google_hotels(self, city: str) -> list[dict[str, Any]]:
        """Fetch REAL live hotels, ratings, review counts, and THB nightly prices from Google Hotels."""
        import html as htmllib
        import urllib.request

        q = urllib.parse.quote(f"โรงแรม {city}")
        url = f"https://www.google.com/travel/hotels?q={q}&gl=th&hl=th&curr=THB"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
        }
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=9).read().decode("utf-8", errors="ignore")
        except Exception:
            return []

        hotels: list[dict[str, Any]] = []
        seen: set[str] = set()
        patterns = [
            r'aria-label="([0-9.]+) จาก 5 ดาว จากรีวิว ([0-9,]+) รายการของ ([^"]+)"',
            r'aria-label="([0-9.]+) out of 5 stars from ([0-9,]+) reviews, ([^"]+)"',
        ]
        for pat in patterns:
            for m in re.finditer(pat, body):
                rating = m.group(1)
                reviews = m.group(2)
                name = htmllib.unescape(m.group(3)).strip()
                if not name or name.lower() in seen:
                    continue
                i = m.start()
                chunk = htmllib.unescape(body[max(0, i - 1800): i + 3200])
                raw_thb = re.findall(r"(?:THB\s*|฿)([\d,]{3,7})", chunk)
                prices = []
                for p in raw_thb:
                    digits = p.strip(",").replace(",", "")
                    if digits.isdigit():
                        val = int(digits)
                        if 200 <= val <= 150000:
                            prices.append(val)
                if not prices:
                    # Fallback if Google edge node served USD
                    raw_usd = re.findall(r"\$([\d,]{2,5})", chunk)
                    for u in raw_usd:
                        digits = u.strip(",").replace(",", "")
                        if digits.isdigit():
                            val = int(digits)
                            if 8 <= val <= 4000:
                                prices.append(int(round(val * 34.5)))
                if not prices:
                    continue
                seen.add(name.lower())
                hotels.append({
                    "name": name,
                    "rating": f"{rating} ★ ({reviews} รีวิว)",
                    "room": f"ราคาจริงต่อคืนจาก Google Hotels ({city})",
                    "pricePerNight": prices[0],
                    "live": True,
                })
                if len(hotels) >= 6:
                    break
            if len(hotels) >= 6:
                break

        hotels.sort(key=lambda h: h["pricePerNight"])
        return hotels

    async def search_hotels(
        self,
        query: str,
        date_iso_override: str | None = None,
        nights_override: int | None = None,
        city_override: str | None = None,
    ) -> dict[str, Any]:
        nights_match = re.search(r"(\d+)\s*คืน", query)
        nights = max(1, min(30, int(nights_override))) if nights_override else (int(nights_match.group(1)) if nights_match else 2)
        checkin_dt, date_label = self.parse_travel_date(query, date_iso_override=date_iso_override)
        checkout_dt = checkin_dt + timedelta(days=nights)
        checkin_iso = checkin_dt.strftime("%Y-%m-%d")
        checkout_iso = checkout_dt.strftime("%Y-%m-%d")

        # Extract ANY city / province / country / hotel name
        city = city_override.strip() if city_override and city_override.strip() else None
        if not city:
            m_city = re.search(r"(?:โรงแรม|ที่พัก|hotel)\s*(?:ที่|ใน|แถว|ย่าน)?\s*([ก-๙a-zA-Z0-9\s\-]{2,35})", query, re.I)
            if m_city:
                cand = re.sub(r"\d+\s*คืน.*$", "", m_city.group(1)).strip()
                cand = self._clean_custom_city(cand)
                if len(cand) >= 2:
                    city = cand
        if not city:
            found = self._resolve_city(query)
            city = found["city"].split(" (")[0] if found else "เชียงใหม่"

        city_q = urllib.parse.quote(city)
        live_links = {
            "agoda": f"https://www.agoda.com/th-th/search?textToSearch={city_q}&checkIn={checkin_iso}&los={nights}",
            "booking": f"https://www.booking.com/searchresults.th.html?ss={city_q}&checkin={checkin_iso}&checkout={checkout_iso}",
            "googleHotels": f"https://www.google.com/travel/hotels?q={urllib.parse.quote('Hotels in ' + city)}&gl=th&curr=THB",
            "tripcom": f"https://th.trip.com/hotels/list?cityName={city_q}&checkin={checkin_iso}&checkout={checkout_iso}",
        }

        # Fetch REAL LIVE hotels & nightly THB prices from Google Hotels!
        live_hotels = self._fetch_live_google_hotels(city)
        is_live_price = len(live_hotels) > 0
        if is_live_price:
            hotels = live_hotels
        else:
            hotels = [
                {"name": f"ค้นหาที่พักจริงใน {city} บน Agoda", "rating": "ราคาสด", "room": "คลิกเปิดเช็กราคาและห้องว่างจริง", "pricePerNight": 0, "live": False},
            ]

        draft = {
            "draftId": "dr_" + uuid.uuid4().hex[:6],
            "type": "hotel",
            "title": f"ที่พักใน {city} ({nights} คืน)",
            "city": city,
            "nights": nights,
            "selectedIdx": 0,
            "hotels": hotels,
            "date": f"{date_label} ({nights} คืน)",
            "checkinIso": checkin_iso,
            "checkoutIso": checkout_iso,
            "isLivePrice": is_live_price,
            "priceSource": "🟢 ราคาจริงสดๆ จาก Google Hotels" if is_live_price else "กดลิงก์เช็กราคาสด",
            "liveUrl": live_links["agoda"],
            "liveLinks": live_links,
            "price": hotels[0]["pricePerNight"] * nights,
            "requiresApproval": True,
        }
        self.pending_booking = draft
        return draft

    async def search_restaurants(self, query: str) -> dict[str, Any]:
        guests_match = re.search(r"(\d+)\s*(คน|ที่)", query)
        guests = int(guests_match.group(1)) if guests_match else 2

        restaurant = None
        m_rest = re.search(r"(?:จองโต๊ะร้าน|จองร้านอาหาร|จองร้าน|จองโต๊ะ)\s*([^\d\n]{2,45})", query, re.I)
        if m_rest:
            cand = m_rest.group(1).strip()
            cand = re.sub(r"(เย็นนี้|คืนนี้|พรุ่งนี้|วันนี้|เวลา.*|สำหรับ.*|ให้หน่อย|หน่อย|ที|ครับ|ค่ะ)$", "", cand).strip()
            if cand and cand not in ("อาหาร", "อาหารญี่ปุ่น", "อาหารไทย", "ให้หน่อย", "หน่อย"):
                restaurant = cand

        if not restaurant:
            is_jp = "ญี่ปุ่น" in query or "ซูชิ" in query or "โอมากาเสะ" in query
            restaurant = "Kurokawa Izakaya (ทองหล่อ)" if is_jp else "Baan Rim Nam Bistro"

        q_enc = urllib.parse.quote(restaurant)
        live_links = {
            "maps": f"https://www.google.com/maps/search/?api=1&query={q_enc}",
            "hungryhub": f"https://www.hungryhub.com/th/search?q={q_enc}",
            "wongnai": f"https://www.wongnai.com/businesses?q={q_enc}",
        }

        draft = {
            "draftId": "dr_" + uuid.uuid4().hex[:6],
            "type": "restaurant",
            "title": f"จองโต๊ะ {restaurant}",
            "restaurant": restaurant,
            "guests": guests,
            "date": "วันนี้ เวลา 19:00 น.",
            "liveUrl": live_links["maps"],
            "liveLinks": live_links,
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
        now = datetime.now(BKK_TZ)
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
            f"DESCRIPTION:จองโดย Bosi Thai Assistant สำหรับ {prefs.get('user_name', 'คุณ')}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        return "\r\n".join(lines)
