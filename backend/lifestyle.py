"""Lifestyle superpowers for Bosi: Food & Restaurant Prices, Mood Movies & Player, Shopping Price Comparison, and YouTube/Music Player."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable


def _is_youtube_embeddable(vid: str) -> bool:
    """Verify via YouTube oEmbed that the video allows embedding."""
    try:
        oembed = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json"
        req = urllib.request.Request(oembed, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            return resp.status == 200
    except Exception:
        return False


def _fetch_youtube_video_id(search_query: str) -> str | None:
    """Lookup the top publicly embeddable YouTube videoId without requiring an API key."""
    try:
        q = urllib.parse.quote(search_query)
        req = urllib.request.Request(
            f"https://www.youtube.com/results?search_query={q}",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        html = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
        matches = list(dict.fromkeys(re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)))
        for vid in matches[:5]:
            if _is_youtube_embeddable(vid):
                return vid
        if matches:
            return matches[0]
    except Exception:
        pass
    return None


def _search_itunes(term: str, media: str = "music", limit: int = 3) -> list[dict[str, Any]]:
    """Query Apple's free public iTunes Search API (country=th) for songs or movies."""
    try:
        q = urllib.parse.quote(term)
        url = f"https://itunes.apple.com/search?term={q}&country=th&media={media}&limit={limit}"
        req = urllib.request.Request(url, headers={"User-Agent": "BosiAssistant/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
        return data.get("results", [])
    except Exception:
        return []


def _extract_json_block(text: str | None) -> Any | None:
    if not text:
        return None
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    raw = m.group(1) if m else text
    start = min((i for i in (raw.find("{"), raw.find("[")) if i != -1), default=-1)
    if start == -1:
        return None
    try:
        return json.loads(raw[start:])
    except Exception:
        return None


# ============================================================================
# 1. FOOD & RESTAURANT RECOMMENDATIONS WITH PRICES
# ============================================================================
FOOD_CATALOG: dict[str, list[dict[str, Any]]] = {
    "japanese": [
        {
            "name": "Kurokawa Izakaya & Ramen",
            "menu": "ทงคตสึราเมนชาชู / ข้าวหน้าแซลมอนย่างไฟ",
            "priceRange": "฿189 – ฿350",
            "avgPrice": 260,
            "rating": "4.8 ★",
            "area": "ทองหล่อ / พร้อมพงษ์",
            "vibe": "ซุปเคี่ยวเข้มข้น บรรยากาศอบอุ่นแบบอิซากายะ",
        },
        {
            "name": "Shinkanzen Sushi",
            "menu": "ซูชิแซลมอนเริ่มต้นคำละ ฿11 / ข้าวหน้าหมูทอดทงคัตสึ",
            "priceRange": "฿89 – ฿220",
            "avgPrice": 150,
            "rating": "4.6 ★",
            "area": "หลายสาขาทั่วกรุงเทพฯ",
            "vibe": "คุ้มค่า อร่อยเร็ว เหมาะกับมื้อสบายๆ",
        },
        {
            "name": "Maguro Sushi",
            "menu": "แซลมอนซาชิมิ / โรลฟัวกราส์",
            "priceRange": "฿350 – ฿750",
            "avgPrice": 520,
            "rating": "4.7 ★",
            "area": "สยาม / พระราม 9 / ราชพฤกษ์",
            "vibe": "วัตถุดิบพรีเมียม ปลาสดชิ้นหนา",
        },
    ],
    "spicy": [
        {
            "name": "เผ็ดมาร์ค (Phed Mark)",
            "menu": "ข้าวกะเพราเนื้อดรายเอจไข่เป็ดดาวกรอบ",
            "priceRange": "฿129 – ฿240",
            "avgPrice": 175,
            "rating": "4.7 ★",
            "area": "เอกมัย",
            "vibe": "เผ็ดสะใจ เลือกระดับความเผ็ดได้ 5 ระดับ",
        },
        {
            "name": "ส้มตำนัว (Somtum Nua)",
            "menu": "ตำมั่ว / ไก่ทอดสมุนไพร / ผัดขนมจีน",
            "priceRange": "฿95 – ฿260",
            "avgPrice": 190,
            "rating": "4.6 ★",
            "area": "สยามสแควร์ / เซ็นทรัลเวิลด์",
            "vibe": "แซ่บจัดจ้าน กินกับเพื่อนสนุก",
        },
        {
            "name": "แซ่บวัน รัชดา",
            "menu": "ส้มตำปูปลาร้า / คอหมูย่าง / ต้มแซ่บกระดูกอ่อน",
            "priceRange": "฿60 – ฿180",
            "avgPrice": 120,
            "rating": "4.5 ★",
            "area": "รัชดาภิเษก",
            "vibe": "ราคาเป็นมิตร รสจัดจ้านถึงเครื่อง",
        },
    ],
    "shabu": [
        {
            "name": "สุกี้ตี๋น้อย",
            "menu": "บุฟเฟ่ต์ชาบูหมูสไลซ์ เนื้อออสเตรเลีย ชีสไม่อั้น",
            "priceRange": "฿276 Net (รวมรีฟิลน้ำ)",
            "avgPrice": 276,
            "rating": "4.6 ★",
            "area": "สาขาทั่วกรุงเทพฯ & ปริมณฑล",
            "vibe": "เปิดดึกถึงตี 5 คุ้มสุดในงบไม่เกิน 300",
        },
        {
            "name": "Mo-Mo-Paradise",
            "menu": "บุฟเฟ่ต์ชาบู-สุกี้ยากี้ญี่ปุ่น เนื้อ US/AUS + ไข่ไก่ทานดิบได้",
            "priceRange": "฿659 Net",
            "avgPrice": 659,
            "rating": "4.8 ★",
            "area": "เซ็นทรัล / เดอะมอลล์ ทุกสาขาใหญ่",
            "vibe": "น้ำดำเข้มข้น เนื้อคุณภาพดีมาก",
        },
        {
            "name": "CQK Mala Hotpot",
            "menu": "หม่าล่าหม้อไฟซุป 3 ช่อง ฟองเต้าหู้ทอด ไส้เป็ด",
            "priceRange": "฿350 – ฿600 / คน",
            "avgPrice": 450,
            "rating": "4.7 ★",
            "area": "ห้วยขวาง / บรรทัดทอง / เอกมัย",
            "vibe": "ชาลิ้นหอมเครื่องเทศจีนแท้ๆ",
        },
    ],
    "budget": [
        {
            "name": "เจ๊โอว ข้าวต้มเป็ด (บรรทัดทอง)",
            "menu": "มาม่าโอ้โหหมูกรอบ / ยำแซลมอน / ข้าวต้มเป็ด",
            "priceRange": "฿70 – ฿250",
            "avgPrice": 140,
            "rating": "4.6 ★",
            "area": "บรรทัดทอง",
            "vibe": "สายกินดึกห้ามพลาด หมูกรอบเด็ดมาก",
        },
        {
            "name": "กะเพราตาแป๊ะ / ร้านตามสั่งเจ้าดังใกล้คุณ",
            "menu": "ข้าวกะเพราหมูกรอบไข่ดาวไม่สุก + ต้มจืดเต้าหู้หมูสับ",
            "priceRange": "฿55 – ฿85",
            "avgPrice": 70,
            "rating": "4.7 ★",
            "area": "ย่านใกล้บ้านคุณ",
            "vibe": "ประหยัด อิ่มไว สั่งเดลิเวอรีสะดวก",
        },
        {
            "name": "โกอ่างข้าวมันไก่ประตูน้ำ",
            "menu": "ข้าวมันไก่ตอนเนื้อน่อง + น้ำซุปฟักมะนาวดอง",
            "priceRange": "฿60 – ฿120",
            "avgPrice": 80,
            "rating": "4.5 ★",
            "area": "ประตูน้ำ / พารากอน",
            "vibe": "ไก่นุ่ม ข้าวหอม น้ำจิ้มเต้าเจี้ยวกลมกล่อม",
        },
    ],
    "general": [
        {
            "name": "Baan Rim Nam Bistro",
            "menu": "ข้าวผัดปูก้อน / ต้มยำกุ้งแม่น้ำ / ปลากะพงทอดน้ำปลา",
            "priceRange": "฿180 – ฿420",
            "avgPrice": 290,
            "rating": "4.7 ★",
            "area": "อารีย์ / ริมน้ำ",
            "vibe": "อาหารไทยรสมือดี บรรยากาศชิลล์",
        },
        {
            "name": "Kurokawa Izakaya & Ramen",
            "menu": "ทงคตสึราเมนชาชู / ข้าวหน้าแซลมอนย่างไฟ",
            "priceRange": "฿189 – ฿350",
            "avgPrice": 260,
            "rating": "4.8 ★",
            "area": "ทองหล่อ",
            "vibe": "อุ่นท้อง สบายใจ เหมาะกับทุกมื้อ",
        },
        {
            "name": "สุกี้ตี๋น้อย",
            "menu": "บุฟเฟ่ต์ชาบูหมู-เนื้อสไลซ์",
            "priceRange": "฿276 Net",
            "avgPrice": 276,
            "rating": "4.6 ★",
            "area": "หลายสาขา",
            "vibe": "อิ่มคุ้ม เปิดถึงดึก",
        },
    ],
}


def _fetch_real_nearby_restaurants(lat: float, lon: float, keyword: str = "[restaurant]") -> list[dict[str, Any]]:
    """Fetch REAL nearby restaurants/cafes around GPS (lat, lon) via OpenStreetMap Nominatim (free, no API key)."""
    import math

    delta = 0.025  # ~2.5 km bounding box
    viewbox = f"{lon - delta},{lat + delta},{lon + delta},{lat - delta}"
    kw = (keyword or "").strip()
    search_q = "[restaurant]" if (not kw or len(kw) < 2 or kw.lower() in {"restaurant", "อาหาร", "ร้านอาหาร"}) else kw
    url = (
        f"https://nominatim.openstreetmap.org/search?format=json&q={urllib.parse.quote(search_q)}"
        f"&viewbox={viewbox}&bounded=1&limit=8&accept-language=th"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BosiAssistant/1.0 (https://bosi-assistant.vercel.app)"})
        rows = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
    except Exception:
        return []

    def haversine_m(lat2: float, lon2: float) -> int:
        r = 6371000.0
        p1, p2 = math.radians(lat), math.radians(lat2)
        dp, dl = math.radians(lat2 - lat), math.radians(lon2 - lon)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return int(2 * r * math.asin(min(1.0, math.sqrt(a))))

    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in rows:
        name = (r.get("name") or "").strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        rlat = float(r.get("lat", lat))
        rlon = float(r.get("lon", lon))
        dist_m = haversine_m(rlat, rlon)
        dist_txt = f"{dist_m} ม." if dist_m < 1000 else f"{dist_m / 1000:.1f} กม."
        addr_parts = [p.strip() for p in str(r.get("display_name") or "").split(",")[1:4] if p.strip()]
        area = ", ".join(addr_parts) or "ใกล้ตำแหน่งปัจจุบัน"
        results.append({
            "name": name,
            "menu": f"ร้านจริงห่างจากคุณ {dist_txt}",
            "priceRange": f"ห่าง {dist_txt}",
            "avgPrice": 0,
            "rating": "📍 ร้านจริง (OSM)",
            "area": area,
            "vibe": "กดเปิดแผนที่ Google Maps เพื่อดูเมนู รีวิว และราคาจริง",
            "mapsUrl": f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(name + ' ' + area)}",
            "wongnaiUrl": f"https://www.wongnai.com/businesses?q={urllib.parse.quote(name)}",
            "deliveryUrl": f"https://www.google.com/search?q={urllib.parse.quote(name + ' สั่งเดลิเวอรี Grab LINE MAN')}",
            "live": True,
            "_distM": dist_m,
        })
    results.sort(key=lambda x: x.get("_distM", 999999))
    for item in results:
        item.pop("_distM", None)
    return results[:5]


def recommend_food(
    query: str,
    gemini_fn: Callable[[str, str], str | None] | None = None,
    location: dict[str, Any] | None = None,
) -> dict[str, Any]:
    lower = query.lower()
    budget_match = re.search(r"(\d{2,4})\s*บาท|งบ\s*(\d{2,4})", lower)
    budget = int(budget_match.group(1) or budget_match.group(2)) if budget_match else None
    loc_label = (location or {}).get("label") or ""
    has_gps = bool(location and location.get("lat") is not None and location.get("lon") is not None)

    if any(k in lower for k in ["ญี่ปุ่น", "ซูชิ", "ราเมน", "แซลมอน", "sushi", "ramen"]):
        cat = "japanese"
    elif any(k in lower for k in ["เผ็ด", "แซ่บ", "ส้มตำ", "กะเพรา", "อีสาน", "ยำ"]):
        cat = "spicy"
    elif any(k in lower for k in ["ชาบู", "หม่าล่า", "สุกี้", "บุฟเฟ่ต์", "ปิ้งย่าง", "หมูกระทะ"]):
        cat = "shabu"
    elif any(k in lower for k in ["ประหยัด", "ถูก", "ไม่แพง", "ตามสั่ง", "ข้าวต้ม", "ดึก"]) or (budget and budget <= 150):
        cat = "budget"
    else:
        cat = "general"

    custom_food = re.sub(
        r"(ช่วย|Bosi|โบซี่|แนะนำร้านอาหาร|แนะนำอาหาร|แนะนำร้าน|หาร้านอาหาร|หาร้าน|อยากกิน|กินอะไรดี|กินไรดี|ใกล้ฉัน|แถวนี้|อร่อยๆ?|เด็ดๆ?|ดังๆ?|ดีๆ?|ราคาไม่แพง|ราคาถูก|ราคา|งบ\s*\d+\s*บาท?|ให้หน่อย|หน่อย|ที|ครับ|ค่ะ)",
        " ",
        query,
        flags=re.I,
    )
    custom_food = re.sub(r"\s+", " ", custom_food).strip()

    # If user shared GPS and asks nearby/custom food -> fetch REAL nearby restaurants from OpenStreetMap!
    real_nearby: list[dict[str, Any]] = []
    if has_gps and (any(k in lower for k in ["ใกล้ฉัน", "แถวนี้"]) or (cat == "general" and len(custom_food) >= 2)):
        kw = custom_food if len(custom_food) >= 2 else "restaurant"
        real_nearby = _fetch_real_nearby_restaurants(float(location["lat"]), float(location["lon"]), kw)
        if not real_nearby and kw != "restaurant":
            real_nearby = _fetch_real_nearby_restaurants(float(location["lat"]), float(location["lon"]), "restaurant")

    if real_nearby:
        return {
            "kind": "food",
            "title": f"🍜 ร้านจริงใกล้คุณ ({loc_label or 'GPS ปัจจุบัน'})",
            "subtitle": f"🟢 ดึงพิกัดร้านจริงรอบตัวคุณ ({len(real_nearby)} ร้าน) — กดดูเมนูและราคาบน Google Maps / Wongnai ได้เลย",
            "isLiveData": True,
            "items": real_nearby,
        }

    if cat == "general" and len(custom_food) >= 2:
        price_hint = f"฿{max(50, budget - 60)} – ฿{budget}" if budget else "฿80 – ฿280"
        items = [
            {
                "name": f"{custom_food} เรตติ้งสูงสุด" + (f" ใกล้ {loc_label}" if loc_label else ""),
                "menu": f"ค้นหา {custom_food} พร้อมรีวิวและราคาเมนูจริง",
                "priceRange": price_hint,
                "avgPrice": budget or 160,
                "rating": "ค้นหาสด",
                "area": loc_label or "ใกล้คุณ / Google Maps",
                "vibe": "เปิดดูระยะทางจริง รีวิว และราคาเมนูบน Google Maps",
            },
        ]
    else:
        items = [dict(x) for x in FOOD_CATALOG[cat]]

    if gemini_fn:
        loc_hint = f" แถว {loc_label}" if loc_label else ""
        prompt = (
            f'แนะนำร้านอาหารจริงในไทย 3 ร้านที่ตรงกับคำขอ: "{query}"{loc_hint} '
            f'ตอบกลับเป็น JSON array เท่านั้น รูปแบบ: '
            f'[{{"name":"ชื่อร้าน","menu":"เมนูเด็ด","priceRange":"฿100 - ฿250","avgPrice":180,"rating":"4.7 ★","area":"ย่าน/สาขา","vibe":"จุดเด่นสั้นๆ"}}]'
        )
        parsed = _extract_json_block(gemini_fn(prompt, "คุณคือนักรีวิวอาหารไทย ตอบเป็น JSON array ที่ถูกต้องเท่านั้น"))
        if isinstance(parsed, list) and len(parsed) >= 1 and isinstance(parsed[0], dict) and parsed[0].get("name"):
            items = parsed[:4]

    for item in items:
        search_term = custom_food if len(custom_food) >= 2 else item["name"]
        if has_gps:
            item["mapsUrl"] = f"https://www.google.com/maps/search/{urllib.parse.quote(search_term)}/@{location['lat']},{location['lon']},15z"
        else:
            q_enc = urllib.parse.quote(f"{search_term} {item.get('area', '')}".strip())
            item["mapsUrl"] = f"https://www.google.com/maps/search/?api=1&query={q_enc}"
        item["wongnaiUrl"] = f"https://www.wongnai.com/businesses?q={urllib.parse.quote(f'{search_term} {loc_label}'.strip())}"
        item["deliveryUrl"] = f"https://www.google.com/search?q={urllib.parse.quote(f'{search_term} {loc_label} สั่งเดลิเวอรี Grab LINE MAN'.strip())}"

    return {
        "kind": "food",
        "title": f"🍜 ร้านอาหารและราคา: {custom_food or 'แนะนำ'}" + (f" ({loc_label})" if loc_label else ""),
        "subtitle": f"คัดมาให้ตามคำขอ: \"{query}\"" + (f" (งบ ~฿{budget})" if budget else ""),
        "items": items,
    }


# ============================================================================
# 2. MOOD-BASED MOVIE RECOMMENDATIONS + SEARCH + OPEN/PLAY
# ============================================================================
MOVIE_MOODS: dict[str, dict[str, Any]] = {
    "happy": {
        "label": "คลายเครียด / ตลก / ฟีลกู๊ด",
        "movies": [
            {"title": "พี่มาก..พระโขนง (Pee Mak)", "year": "2013", "genre": "ตลก / โรแมนติก", "rating": "8.1/10", "why": "ขำน้ำตาเล็ด คลายเครียดได้ดีที่สุดตลอดกาล", "platform": "Netflix"},
            {"title": "The Intern (ดิ อินเทิร์น)", "year": "2015", "genre": "ฟีลกู๊ด / คอมเมดี้", "rating": "7.8/10", "why": "อบอุ่นหัวใจ ดูแล้วมีพลังบวกในการทำงานและชีวิต", "platform": "Prime Video"},
            {"title": "สัปเหร่อ (The Undertaker)", "year": "2023", "genre": "ตลก / อบอุ่น", "rating": "7.9/10", "why": "ตลกธรรมชาติ ผสมซึ้งกินใจแบบบ้านๆ", "platform": "Netflix"},
        ],
    },
    "sad": {
        "label": "ซึ้งกินใจ / เศร้า / ฮีลใจ",
        "movies": [
            {"title": "หลานม่า (How to Make Millions Before Grandma Dies)", "year": "2024", "genre": "ดราม่า / ครอบครัว", "rating": "8.5/10", "why": "ซึ้งอบอุ่น เตรียมทิชชู่ไว้ข้างๆ เลยครับ", "platform": "Netflix"},
            {"title": "About Time (ย้อนเวลา ให้เธอ(ปิ๊ง)รัก)", "year": "2013", "genre": "โรแมนติก / ดราม่า", "rating": "8.2/10", "why": "สอนให้รักทุกวันธรรมดาของชีวิต ฮีลใจสุดๆ", "platform": "Netflix"},
            {"title": "Your Name (หลับตาฝัน ถึงชื่อเธอ)", "year": "2016", "genre": "อนิเมะ / โรแมนติก", "rating": "8.4/10", "why": "ภาพสวย เพลงเพราะ อารมณ์ละมุนลึกซึ้ง", "platform": "Netflix"},
        ],
    },
    "romance": {
        "label": "โรแมนติก / ดูกับแฟน",
        "movies": [
            {"title": "แฟนเดย์..แฟนกันแค่วันเดียว (One Day)", "year": "2016", "genre": "โรแมนติก / ดราม่า", "rating": "7.9/10", "why": "วิวฮอกไกโดสวย ฟินปนซึ้ง", "platform": "Netflix"},
            {"title": "La La Land (นครดารา)", "year": "2016", "genre": "โรแมนติก / มิวสิคัล", "rating": "8.0/10", "why": "เพลงเพราะ ภาพฝัน โรแมนติกสุดคลาสสิก", "platform": "Prime Video"},
            {"title": "สิ่งเล็กเล็กที่เรียกว่า...รัก", "year": "2010", "genre": "โรแมนติก / คอมเมดี้", "rating": "7.8/10", "why": "ฟีลแอบรักใสๆ ยิ้มตามทั้งเรื่อง", "platform": "Netflix"},
        ],
    },
    "action": {
        "label": "ตื่นเต้น / แอคชัน / หักมุม",
        "movies": [
            {"title": "Interstellar (ทะยานดาวกู้โลก)", "year": "2014", "genre": "ไซไฟ / ผจญภัย", "rating": "8.7/10", "why": "ยิ่งใหญ่ ลุ้นระทึก และซึ้งกินใจไปพร้อมกัน", "platform": "Netflix"},
            {"title": "Top Gun: Maverick", "year": "2022", "genre": "แอคชัน / ดราม่า", "rating": "8.3/10", "why": "มันส์สะใจ ฉากขับเครื่องบินสุดระห่ำ", "platform": "Netflix"},
            {"title": "ฉลาดเกมส์โกง (Bad Genius)", "year": "2017", "genre": "ระทึกขวัญ / ชิงไหวพริบ", "rating": "8.0/10", "why": "ลุ้นตัวเกร็งตั้งแต่ต้นจนจบเหมือนหนังโจรกรรม", "platform": "Netflix"},
        ],
    },
    "horror": {
        "label": "หลอน / สยองขวัญ / ลุ้นระทึก",
        "movies": [
            {"title": "ธี่หยด (Death Whisperer)", "year": "2023", "genre": "สยองขวัญ / แอคชัน", "rating": "7.6/10", "why": "หลอนระทึก สนุกไม่น่าเบื่อ", "platform": "Netflix"},
            {"title": "ร่างทรง (The Medium)", "year": "2021", "genre": "สยองขวัญ", "rating": "7.4/10", "why": "บรรยากาศชวนขนลุก สมจริงมาก", "platform": "Netflix"},
            {"title": "A Quiet Place (ดินแดนไร้เสียง)", "year": "2018", "genre": "ระทึกขวัญ / ไซไฟ", "rating": "7.6/10", "why": "เงียบกริบจนลืมหายใจ ลุ้นทุกวินาที", "platform": "Prime Video"},
        ],
    },
}


def _build_movie_links(title: str) -> dict[str, str]:
    q = urllib.parse.quote(title)
    return {
        "netflix": f"https://www.netflix.com/search?q={q}",
        "disney": f"https://www.hotstar.com/th/explore?search_query={q}",
        "prime": f"https://www.primevideo.com/search/ref=atv_nb_sr?phrase={q}",
        "youtube": f"https://www.youtube.com/results?search_query={urllib.parse.quote(title + ' trailer พากย์ไทย')}",
    }


def recommend_or_find_movie(query: str, gemini_fn: Callable[[str, str], str | None] | None = None) -> dict[str, Any]:
    lower = query.lower()

    # Check if user asked to search/open a specific movie title
    specific_match = re.search(r"(?:เปิดหนัง|หาหนัง|ดูหนังเรื่อง|เปิดเรื่อง|ดูเรื่อง)\s*(.+)", query, re.I)
    specific_title = None
    if specific_match:
        cand = specific_match.group(1).strip()
        cand = re.sub(r"(ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ|นะ)$", "", cand).strip()
        mood_words = ["เศร้า", "ตลก", "ฮา", "คลายเครียด", "โรแมนติก", "รัก", "แอคชัน", "มันส์", "ผี", "หลอน", "น่ากลัว", "ตามมูด", "ฟีลกู๊ด", "เหงา", "สนุก"]
        if cand and not any(w in cand.lower() for w in mood_words):
            specific_title = cand

    if specific_title:
        vid = _fetch_youtube_video_id(f"{specific_title} official trailer")
        itunes_hits = _search_itunes(specific_title, media="movie", limit=2)
        movies = []
        if itunes_hits:
            for h in itunes_hits:
                t = h.get("trackName") or specific_title
                movies.append({
                    "title": t,
                    "year": (h.get("releaseDate") or "")[:4] or "2024",
                    "genre": h.get("primaryGenreName") or "ภาพยนตร์",
                    "rating": "แนะนำ",
                    "why": (h.get("shortDescription") or h.get("longDescription") or "พร้อมเปิดตัวอย่างและลิงก์รับชมบนสตรีมมิง")[:120],
                    "platform": "Streaming / YouTube",
                    "artwork": h.get("artworkUrl100"),
                    "links": _build_movie_links(t),
                    "youtubeId": _fetch_youtube_video_id(f"{t} trailer") if len(movies) == 0 else None,
                })
        if not movies:
            movies = [{
                "title": specific_title,
                "year": "HD",
                "genre": "ค้นหาภาพยนตร์",
                "rating": "พร้อมเปิดดู",
                "why": f"Bosi ค้นหา \"{specific_title}\" และเตรียมตัวอย่าง + ลิงก์เปิดดูบนแพลตฟอร์มสตรีมมิงไว้ให้แล้วครับ",
                "platform": "Netflix / Disney+ / YouTube",
                "links": _build_movie_links(specific_title),
                "youtubeId": vid,
            }]
        active_vid = movies[0].get("youtubeId") or vid
        return {
            "kind": "movie",
            "title": f"🎬 ผลการค้นหาหนัง: {specific_title}",
            "subtitle": "กดเล่นตัวอย่างในหน้านี้ หรือกดเปิดดูเต็มเรื่องบนสตรีมมิงได้เลย",
            "mood": "ค้นหาเฉพาะเรื่อง",
            "activeYoutubeId": active_vid,
            "activeTitle": movies[0]["title"],
            "items": movies,
        }

    # Otherwise recommend by mood
    if any(k in lower for k in ["เศร้า", "เหงา", "ร้องไห้", "ซึ้ง", "อกหัก", "ฮีลใจ", "เหนื่อย"]):
        mood_key = "sad"
    elif any(k in lower for k in ["โรแมนติก", "รัก", "แฟน", "หวาน", "ฟิน"]):
        mood_key = "romance"
    elif any(k in lower for k in ["มันส์", "แอคชัน", "ตื่นเต้น", "ไซไฟ", "หักมุม", "ลุ้น", "action"]):
        mood_key = "action"
    elif any(k in lower for k in ["ผี", "หลอน", "น่ากลัว", "สยอง", "horror"]):
        mood_key = "horror"
    else:
        mood_key = "happy"

    mood_info = MOVIE_MOODS[mood_key]
    movies = [dict(m) for m in mood_info["movies"]]

    if gemini_fn:
        prompt = (
            f'แนะนำหนัง 3 เรื่องตามอารมณ์/คำขอ: "{query}" '
            f'ตอบกลับเป็น JSON array เท่านั้น รูปแบบ: '
            f'[{{"title":"ชื่อหนัง (English Title)","year":"2023","genre":"แนวหนัง","rating":"8.2/10","why":"เหตุผลที่เหมาะกับมูดนี้สั้นๆ","platform":"Netflix"}}]'
        )
        parsed = _extract_json_block(gemini_fn(prompt, "คุณคือนักแนะนำหนัง ตอบเป็น JSON array ที่ถูกต้องเท่านั้น"))
        if isinstance(parsed, list) and len(parsed) >= 1 and isinstance(parsed[0], dict) and parsed[0].get("title"):
            movies = parsed[:3]

    first_vid = _fetch_youtube_video_id(f"{movies[0]['title']} official trailer")
    for idx, m in enumerate(movies):
        m["links"] = _build_movie_links(m["title"])
        m["youtubeId"] = first_vid if idx == 0 else None

    return {
        "kind": "movie",
        "title": f"🎬 หนังแนะนำตามมูด: {mood_info['label']}",
        "subtitle": "กดเปิดตัวอย่างในหน้านี้ หรือคลิกเปิดดูเต็มเรื่องบน Netflix / Disney+ / Prime ได้เลย",
        "mood": mood_info["label"],
        "activeYoutubeId": first_vid,
        "activeTitle": movies[0]["title"],
        "items": movies,
    }


# ============================================================================
# 3. SHOPPING SEARCH & MULTI-STORE PRICE COMPARISON
# ============================================================================
PRODUCT_PRESETS: dict[str, dict[str, Any]] = {
    "หูฟัง": {
        "product": "Sony WH-1000XM5 / หูฟังไร้สายตัดเสียงรบกวน (ANC)",
        "offers": [
            {"store": "Shopee Mall (Sony Official)", "price": 10990, "shipping": "ส่งฟรี + โค้ดลดเพิ่ม ฿500", "rating": "4.9 ★", "badge": "ถูกที่สุด"},
            {"store": "Lazada LazMall (Audio Pro)", "price": 11490, "shipping": "ส่งฟรีใน 1-2 วัน", "rating": "4.8 ★", "badge": "ส่งไว"},
            {"store": "Power Buy / Mercular", "price": 12490, "shipping": "ผ่อน 0% 10 เดือน ประกันศูนย์ไทย", "rating": "4.9 ★", "badge": "ประกันศูนย์"},
        ],
    },
    "คีย์บอร์ด": {
        "product": "Keychron / Mechanical Keyboard ไร้สาย 75%",
        "offers": [
            {"store": "Shopee Mall (Keychron TH)", "price": 2390, "shipping": "ส่งฟรี + คีย์แคปภาษาไทย", "rating": "4.9 ★", "badge": "ถูกที่สุด"},
            {"store": "Lazada LazMall", "price": 2550, "shipping": "ส่งฟรี เก็บโค้ดลด 10%", "rating": "4.8 ★", "badge": "ยอดนิยม"},
            {"store": "Advice / Mercular", "price": 2690, "shipping": "ประกันศูนย์ไทย 1 ปี", "rating": "4.9 ★", "badge": "ร้านไอที"},
        ],
    },
    "ipad": {
        "product": "iPad Air M2 (11-inch, 128GB Wi-Fi)",
        "offers": [
            {"store": "Shopee Mall (Apple Flagship)", "price": 19900, "shipping": "ส่งฟรี + โค้ด Mall ลดเพิ่ม", "rating": "4.9 ★", "badge": "ถูกที่สุด"},
            {"store": "Lazada Apple Flagship Store", "price": 20400, "shipping": "ส่งด่วน กทม. ภายในวัน", "rating": "4.9 ★", "badge": "ส่งไว"},
            {"store": "Studio 7 / Banana IT", "price": 21900, "shipping": "ผ่อน 0% 10 เดือน รับที่สาขาได้", "rating": "4.8 ★", "badge": "รับหน้าร้าน"},
        ],
    },
    "iphone": {
        "product": "iPhone 16 (128GB เครื่องศูนย์ไทย)",
        "offers": [
            {"store": "Shopee Apple Flagship", "price": 26900, "shipping": "ส่งฟรี ประกันศูนย์ Apple 1 ปี", "rating": "4.9 ★", "badge": "ถูกที่สุด"},
            {"store": "Lazada Apple Flagship", "price": 27400, "shipping": "ส่งฟรี มีประกันขนส่ง", "rating": "4.9 ★", "badge": "LazMall"},
            {"store": "Studio 7 / Advice", "price": 28900, "shipping": "ผ่อน 0% + เทรดเครื่องเก่าได้", "rating": "4.8 ★", "badge": "รับหน้าร้าน"},
        ],
    },
    "เมาส์": {
        "product": "Logitech MX Master 3S / เมาส์ไร้สายเงียบ",
        "offers": [
            {"store": "Shopee Mall (Logitech Official)", "price": 2990, "shipping": "ส่งฟรี + คูปองร้าน", "rating": "4.9 ★", "badge": "ถูกที่สุด"},
            {"store": "Lazada Logitech Flagship", "price": 3150, "shipping": "ส่งฟรี ประกัน 1 ปี", "rating": "4.8 ★", "badge": "LazMall"},
            {"store": "Banana IT / JIB", "price": 3390, "shipping": "รับของที่สาขาได้ทันที", "rating": "4.9 ★", "badge": "ร้านไอที"},
        ],
    },
}


def _extract_product_name(query: str) -> str:
    cleaned = re.sub(
        r"(ช่วย|Bosi|โบซี่|หาของ|อยากจะซื้อ|อยากซื้อ|หาซื้อ|เทียบราคา|เปรียบเทียบราคา|เช็คราคา|เช็กราคา|ราคา|ให้หน่อย|ให้ด้วย|ที|หน่อย|ครับ|ค่ะ|เอามาโชว์)",
        " ",
        query,
        flags=re.I,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned if len(cleaned) >= 2 else "หูฟังไร้สาย"


ACCESSORY_KEYWORDS = [
    "ฟองน้ำ", "อะไหล่", "ฝาครอบ", "ซิลิโคน", "เคส", "ฟิล์ม", "สายชาร์จ", "แผ่นรอง",
    "ที่ครอบ", "ปลอก", "กระเป๋าใส่", "กันรอย", "ขาตั้ง", "โมเดล", "เรซิ่น", "พวงกุญแจ", "ตุ๊กตา", "สติ๊กเกอร์",
    "protector", "sleeve", "case", "cover", "earpad", "ear pad", "cushion", "cable", "adapter", "film", "glass", "compatible with",
]


def _tokenize_query(q: str) -> list[str]:
    """Split product query into meaningful Thai/English tokens."""
    raw_tokens = re.findall(r"[ก-๙]+|[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)?", q.lower())
    stop = {"ราคา", "รุ่น", "แบบ", "ของ", "แท้", "ใหม่", "สี", "บาท", "หน่อย"}
    return [t for t in raw_tokens if len(t) >= 2 and t not in stop]


def _relevance_score(product_query: str, title: str) -> float:
    """Return 0.0–1.0 relevance score. Rejects unrelated items and 'สำหรับ/for <query>' accessories."""
    q_norm = re.sub(r"\s+", "", product_query.lower())
    t_lower = title.lower()
    t_norm = re.sub(r"\s+", "", t_lower)

    # Reject listings that only mention the target product after "สำหรับ" or "for " (e.g. "ลำโพง สำหรับ WH-1000XM5")
    for_idx = t_lower.find("สำหรับ")
    if for_idx == -1:
        for_idx = t_lower.find(" for ")
    if for_idx > 4:
        before_for = t_lower[:for_idx]
        before_norm = re.sub(r"\s+", "", before_for)
        tokens_check = _tokenize_query(product_query)
        # If the main identifying token only appears AFTER "สำหรับ", it's an accessory/companion item!
        if q_norm not in before_norm and tokens_check and not all(
            (tk in before_for or tk.replace("-", "") in before_norm) for tk in tokens_check
        ):
            return 0.0

    # Exact phrase match (ignoring spaces) -> highest confidence
    if q_norm and q_norm in t_norm:
        return 1.0

    tokens = _tokenize_query(product_query)
    if not tokens:
        return 0.0

    matched = 0
    for tok in tokens:
        tok_compact = tok.replace("-", "")
        if tok in t_lower or tok_compact in t_norm:
            matched += 1

    # Single-token Thai/English query (like "หมูกรอบ") MUST match that token!
    if len(tokens) == 1:
        return 1.0 if matched == 1 else 0.0

    # Multi-token query: require at least 2 tokens and >= 60% overlap
    ratio = matched / len(tokens)
    if matched >= 2 and ratio >= 0.6:
        return ratio
    return 0.0


def _fetch_live_priceza(product_query: str) -> list[dict[str, Any]]:
    """Fetch REAL live product listings and THB prices across Thai stores from Priceza Thailand, strictly filtered for relevance and sorted by price."""
    import html as htmllib

    url = "https://www.priceza.com/s/%E0%B8%A3%E0%B8%B2%E0%B8%84%E0%B8%B2/" + urllib.parse.quote(product_query)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
    }
    try:
        body = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=8).read().decode("utf-8", errors="ignore")
    except Exception:
        return []

    q_lower = product_query.lower()
    user_wants_accessory = any(k in q_lower for k in ACCESSORY_KEYWORDS)

    cards = re.split(r'data-product-url="', body)[1:]
    raw_items: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for c in cards:
        href_m = re.match(r'([^"]+)"', c)
        name_m = re.search(r'pz-pdb_name[^"]*"[^>]*>.*?<a[^>]*>(.*?)</a>', c, re.S)
        price_m = re.search(r'pdb-price-unit"[^>]*>[^<]*</span><span[^>]*content="([\d.]+)"', c)
        store_m = re.search(r'pz-pdb_merchant-seller"[^>]*>(.*?)</span>', c, re.S)
        img_m = re.search(r'pz-pdb_media--img[^"]*"[^>]*?(?:src|data-original)="(https?://[^"]+)"', c)
        if not (name_m and price_m and store_m):
            continue
        price = int(float(price_m.group(1)))
        if price <= 0:
            continue
        name = htmllib.unescape(re.sub(r"<[^>]+>", "", name_m.group(1)).strip())
        store = htmllib.unescape(re.sub(r"<[^>]+>", "", store_m.group(1)).strip())

        if not user_wants_accessory and any(ak in name.lower() for ak in ACCESSORY_KEYWORDS):
            continue

        # STRICT relevance check: drop unrelated products and companion accessories
        score = _relevance_score(product_query, name)
        if score <= 0.0:
            continue

        link = "https://www.priceza.com" + href_m.group(1) if (href_m and href_m.group(1).startswith("/")) else url
        image = img_m.group(1) if img_m else None
        key = (store.lower(), price)
        if key in seen:
            continue
        seen.add(key)
        raw_items.append({
            "store": store,
            "productTitle": name,
            "price": price,
            "relevance": score,
            "shipping": "ราคาจริงสดๆ จาก Priceza Thailand",
            "rating": "ร้านค้ายืนยัน",
            "image": image,
            "url": link,
            "live": True,
        })

    if not raw_items:
        return []

    # Remove extreme low-price outliers for expensive electronics (e.g., spare parts)
    prices_sorted = sorted(i["price"] for i in raw_items)
    p75 = prices_sorted[int(len(prices_sorted) * 0.75)]
    if p75 >= 2000:
        filtered = [i for i in raw_items if i["price"] >= int(p75 * 0.25)]
        if filtered:
            raw_items = filtered

    # Sort by highest relevance first (exact matches), then lowest price
    raw_items.sort(key=lambda x: (-x["relevance"], x["price"]))

    # Pick diverse stores first, then fill up to 6 items
    picked: list[dict[str, Any]] = []
    used_stores: set[str] = set()
    for it in raw_items:
        st = it["store"].lower()
        if st not in used_stores:
            used_stores.add(st)
            picked.append(it)
        if len(picked) >= 6:
            break
    if len(picked) < 6:
        for it in raw_items:
            if it not in picked:
                picked.append(it)
            if len(picked) >= 6:
                break

    # CRITICAL: ALWAYS strictly sort final list by price ascending (cheapest -> highest)!
    picked.sort(key=lambda x: x["price"])
    return picked


def compare_shopping(query: str, gemini_fn: Callable[[str, str], str | None] | None = None) -> dict[str, Any]:
    lower = query.lower()
    product_query = _extract_product_name(query)
    budget_match = re.search(r"งบ\s*(\d{3,6})|ไม่เกิน\s*(\d{3,6})", lower)
    budget = int(budget_match.group(1) or budget_match.group(2)) if budget_match else None

    # 1. Try REAL LIVE multi-store price comparison from Priceza Thailand first!
    live_offers = _fetch_live_priceza(product_query)
    is_live_price = len(live_offers) > 0

    q_enc = urllib.parse.quote(product_query)
    priceza_search_url = f"https://www.priceza.com/s/%E0%B8%A3%E0%B8%B2%E0%B8%84%E0%B8%B2/{q_enc}"

    if is_live_price:
        product_name = product_query
        offers = sorted(live_offers, key=lambda o: int(o.get("price", 0)))
        for idx, o in enumerate(offers):
            o["isBest"] = idx == 0
            o["badge"] = "ถูกที่สุด" if idx == 0 else ("อันดับ " + str(idx + 1))
    else:
        # Honest direct-search links instead of showing mismatched items!
        product_name = product_query
        offers = [
            {"store": "Shopee TH (ค้นหาตรงรุ่น)", "productTitle": f"ค้นหา \"{product_name}\" บน Shopee (เรียงราคาต่ำ→สูง)", "price": 0, "shipping": "คลิกเปิดเช็กราคาจริงบน Shopee", "rating": "Shopee", "url": f"https://shopee.co.th/search?keyword={q_enc}&sortBy=price", "isBest": True, "badge": "ค้นหาตรง", "live": False},
            {"store": "Lazada TH (ค้นหาตรงรุ่น)", "productTitle": f"ค้นหา \"{product_name}\" บน Lazada (เรียงราคาต่ำ→สูง)", "price": 0, "shipping": "คลิกเปิดเช็กราคาจริงบน Lazada", "rating": "Lazada", "url": f"https://www.lazada.co.th/catalog/?q={q_enc}&sort=priceasc", "isBest": False, "badge": "ค้นหาตรง", "live": False},
            {"store": "Priceza TH (เทียบหลายร้าน)", "productTitle": f"ค้นหา \"{product_name}\" บน Priceza", "price": 0, "shipping": "เทียบราคาร้านค้าในไทย", "rating": "Priceza", "url": priceza_search_url, "isBest": False, "badge": "เทียบราคา", "live": False},
        ]

    priced = [int(o.get("price", 0)) for o in offers if int(o.get("price", 0)) > 0]
    best = offers[0]
    min_price = min(priced) if priced else 0
    max_price = max(priced) if priced else 0
    savings = max(0, max_price - min_price)

    return {
        "kind": "shopping",
        "title": f"🛒 เทียบราคา: {product_name}",
        "subtitle": (
            f"🟢 ราคาจริงสดๆ ที่ตรงกับ \"{product_name}\" ({len(offers)} รายการ เรียงถูก→แพง)" + (f" • ประหยัดได้สูงสุด ฿{savings:,}" if savings > 0 else "")
            if is_live_price
            else f"ไม่พบรายการที่ตรงชื่อ \"{product_name}\" บน Priceza โดยตรง — กดลิงก์ค้นหาแบบเรียงราคาถูก→แพงบน Shopee / Lazada ได้เลย"
        ),
        "isLivePrice": is_live_price,
        "priceSource": "Priceza Thailand (ราคาจริงสดๆ)" if is_live_price else "ลิงก์ค้นหาสด",
        "product": product_name,
        "bestPrice": min_price,
        "bestStore": best.get("store", ""),
        "savings": savings,
        "quickLinks": {
            "priceza": priceza_search_url,
            "shopee": f"https://shopee.co.th/search?keyword={q_enc}&sortBy=price",
            "lazada": f"https://www.lazada.co.th/catalog/?q={q_enc}&sort=priceasc",
            "google": f"https://www.google.com/search?tbm=shop&q={q_enc}",
        },
        "offers": offers,
    }


# ============================================================================
# 4. MUSIC PLAYER (YOUTUBE EMBED + YOUTUBE MUSIC + SPOTIFY + APPLE MUSIC)
# ============================================================================
MUSIC_MOODS: dict[str, dict[str, str]] = {
    "chill": {"label": "เพลงชิลๆ / ทำงาน Lofi", "search": "lofi hip hop radio beats to relax study", "fallbackVid": "jfKfPfyJRdk"},
    "sad": {"label": "เพลงไทยเศร้าๆ ฟังสบาย", "search": "Three Man Down ฝนตกไหม official mv", "fallbackVid": "ENnGPkhVu2g"},
    "happy": {"label": "เพลงไทยสนุกๆ อารมณ์ดี", "search": "NONT TANONT โต๊ะริม official mv", "fallbackVid": "m_rQ2h9yQ1Y"},
    "focus": {"label": "เพลงโฟกัสอ่านหนังสือ / ทำงาน", "search": "piano chill study focus instrumental", "fallbackVid": "4oStw0r33so"},
}


def _extract_music_favorites(memories: list[dict[str, Any]] | None) -> tuple[list[str], list[str]]:
    """Extract favorite songs and favorite artists saved in Bosi's Memory."""
    fav_songs: list[str] = []
    fav_artists: list[str] = []
    for m in memories or []:
        tag = str(m.get("tag") or "")
        txt = str(m.get("text") or "").strip()
        if not txt:
            continue
        if tag == "เพลงที่ชอบ":
            clean = re.sub(r"^(?:ชอบเพลง|เพลงที่ชอบ(?:คือ)?|จำไว้ว่าชอบเพลง)\s*", "", txt).strip(" \"'")
            if clean:
                fav_songs.append(clean)
        elif tag == "นักร้องที่ชอบ":
            clean = re.sub(r"^(?:ชอบนักร้อง|ชอบศิลปิน|ชอบวง|นักร้องที่ชอบ(?:คือ)?|ศิลปินที่ชอบ(?:คือ)?)\s*", "", txt).strip(" \"'")
            if clean:
                fav_artists.append(clean)
        else:
            ms = re.search(r"(?:ชอบเพลง|เพลงที่ชอบ(?:คือ)?)\s*([^\n]+)", txt)
            if ms:
                fav_songs.append(ms.group(1).strip(" \"'"))
            ma = re.search(r"(?:ชอบนักร้อง|ชอบศิลปิน|ชอบวง|นักร้องที่ชอบ(?:คือ)?|ศิลปินที่ชอบ(?:คือ)?)\s*([^\n]+)", txt)
            if ma:
                fav_artists.append(ma.group(1).strip(" \"'"))
    return fav_songs, fav_artists


def play_music(query: str, memories: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    import random

    lower = query.lower()
    fav_songs, fav_artists = _extract_music_favorites(memories)

    wants_fav_artist = any(k in lower for k in ["นักร้องที่ชอบ", "ศิลปินที่ชอบ", "วงที่ชอบ", "นักร้องที่จำ", "ศิลปินที่จำ"])
    wants_fav_song = any(k in lower for k in ["เพลงที่ชอบ", "เพลงโปรด", "ที่ชอบที่ชอบ", "เพลงที่จำไว้", "เพลงที่ฉันชอบ", "เพลงที่ผมชอบ"])

    used_memory_note = ""
    fallback_vid = "jfKfPfyJRdk"
    track_limit = 5

    if wants_fav_artist:
        if fav_artists:
            chosen_artist = random.choice(fav_artists)
            search_term = f"{chosen_artist} official mv"
            label = f"เพลงของ {chosen_artist} (นักร้องที่ชอบ)"
            itunes_query = chosen_artist
            used_memory_note = f"ดึงจากความจำ: นักร้องที่คุณชอบคือ {chosen_artist}"
            track_limit = 6
        else:
            search_term = "NONT TANONT โต๊ะริม official mv"
            label = "ยังไม่ได้บันทึกนักร้องที่ชอบ — เปิดเพลงฮิตให้ก่อนครับ"
            itunes_query = "NONT TANONT"
            used_memory_note = "ยังไม่มีนักร้องที่ชอบในความจำ — ลองพิมพ์ว่า 'ฉันชอบนักร้อง Three Man Down' ได้เลย!"
    elif wants_fav_song:
        if fav_songs:
            chosen_song = random.choice(fav_songs)
            search_term = f"{chosen_song} official mv"
            label = f"{chosen_song} (เพลงโปรดของคุณ)"
            itunes_query = chosen_song
            used_memory_note = f"ดึงจากความจำ: เพลงที่คุณชอบคือ {chosen_song}"
        elif fav_artists:
            chosen_artist = random.choice(fav_artists)
            search_term = f"{chosen_artist} official mv"
            label = f"เพลงของ {chosen_artist} (นักร้องที่ชอบ)"
            itunes_query = chosen_artist
            used_memory_note = f"ดึงจากความจำ: นักร้องที่คุณชอบคือ {chosen_artist}"
            track_limit = 6
        else:
            search_term = "Three Man Down ฝนตกไหม official mv"
            label = "ยังไม่ได้บันทึกเพลงที่ชอบ — เปิดเพลงฮิตให้ก่อนครับ"
            itunes_query = "Three Man Down"
            used_memory_note = "ยังไม่มีเพลงที่ชอบในความจำ — ลองพิมพ์ว่า 'ฉันชอบเพลง ฝนตกไหม' หรือกดปุ่ม ❤️ จำเพลงนี้ ได้เลย!"
    else:
        m = re.search(r"(?:เปิดเพลง|ฟังเพลง|เล่นเพลง|หาเพลง|play)\s*(.+)", query, re.I)
        song_req = m.group(1).strip() if m else query.strip()
        song_req = re.sub(r"(ใน\s*youtube|ในยูทูป|ใน\s*spotify|บน\s*youtube|บนยูทูป|ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ|นะ)$", "", song_req, flags=re.I).strip()
        search_term = song_req
        label = song_req
        itunes_query = song_req

        if not song_req or any(w in song_req for w in ["ชิล", "ทำงาน", "lofi", "สบายๆ", "ฟังสบาย"]):
            preset = MUSIC_MOODS["chill"]
            search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]
            itunes_query = "lofi chill"
        elif song_req in ("เศร้า", "เศร้าๆ", "เหงา", "อกหัก"):
            preset = MUSIC_MOODS["sad"]
            search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]
            itunes_query = "Three Man Down ฝนตกไหม"
        elif song_req in ("สนุก", "สนุกๆ", "อารมณ์ดี", "มันส์ๆ"):
            preset = MUSIC_MOODS["happy"]
            search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]
            itunes_query = "NONT TANONT โต๊ะริม"
        elif song_req in ("โฟกัส", "อ่านหนังสือ"):
            preset = MUSIC_MOODS["focus"]
            search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]
            itunes_query = "piano study"

    vid = _fetch_youtube_video_id(search_term) or fallback_vid
    itunes_tracks = _search_itunes(itunes_query, media="music", limit=track_limit)
    tracks = [
        {
            "title": t.get("trackName") or label,
            "artist": t.get("artistName") or "YouTube Music",
            "artwork": t.get("artworkUrl100"),
            "previewUrl": t.get("previewUrl"),
        }
        for t in itunes_tracks
    ]

    detected_song = tracks[0]["title"] if tracks else label
    detected_artist = tracks[0]["artist"] if tracks else ""
    preview_url = tracks[0].get("previewUrl") if tracks else None

    q_enc = urllib.parse.quote(itunes_query or label)
    return {
        "kind": "music",
        "title": f"🎵 กำลังเปิด: {label}",
        "subtitle": used_memory_note or "เล่นบนหน้านี้ได้เลย หรือสลับไปเปิดบนแอปเพลงโปรดของคุณ",
        "query": label,
        "detectedSong": detected_song,
        "detectedArtist": detected_artist,
        "previewUrl": preview_url,
        "favoriteSongs": fav_songs,
        "favoriteArtists": fav_artists,
        "youtubeId": vid,
        "tracks": tracks,
        "appLinks": {
            "youtube": f"https://www.youtube.com/watch?v={vid}",
            "ytmusic": f"https://music.youtube.com/search?q={q_enc}",
            "spotify": f"https://open.spotify.com/search/{q_enc}",
            "apple": f"https://music.apple.com/th/search?term={q_enc}",
        },
    }
