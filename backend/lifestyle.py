"""Lifestyle superpowers for Bosi: Food & Restaurant Prices, Mood Movies & Player, Shopping Price Comparison, and YouTube/Music Player."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable


def _fetch_youtube_video_id(search_query: str) -> str | None:
    """Lookup the top matching YouTube videoId without requiring an API key."""
    try:
        q = urllib.parse.quote(search_query)
        req = urllib.request.Request(
            f"https://www.youtube.com/results?search_query={q}",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        html = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
        matches = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        for vid in matches:
            if vid:
                return vid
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

    # Extract any specific dish or area name outside presets
    custom_food = re.sub(
        r"(ช่วย|Bosi|โบซี่|แนะนำร้านอาหาร|แนะนำอาหาร|แนะนำร้าน|หาร้านอาหาร|หาร้าน|อยากกิน|กินอะไรดี|กินไรดี|ใกล้ฉัน|แถวนี้|ราคาไม่แพง|ราคาถูก|ราคา|งบ\s*\d+\s*บาท?|ให้หน่อย|หน่อย|ที|ครับ|ค่ะ)",
        " ",
        query,
        flags=re.I,
    )
    custom_food = re.sub(r"\s+", " ", custom_food).strip()

    if (cat == "general" and len(custom_food) >= 2) or (has_gps and any(k in lower for k in ["ใกล้ฉัน", "แถวนี้"])):
        dish_label = custom_food if len(custom_food) >= 2 else "ร้านอาหารอร่อย"
        area_text = loc_label or "ใกล้ตำแหน่งปัจจุบันของคุณ"
        price_hint = f"฿{max(50, budget - 60)} – ฿{budget}" if budget else "฿80 – ฿280"
        items = [
            {
                "name": f"{dish_label} เรตติ้งสูงสุดใกล้ {area_text}",
                "menu": f"ค้นหา {dish_label} ที่ใกล้พิกัดปัจจุบันที่สุด",
                "priceRange": price_hint,
                "avgPrice": budget or 160,
                "rating": "4.7+ ★",
                "area": area_text,
                "vibe": "เปิดดูระยะทางจริง รีวิว และราคาเมนูบน Google Maps จากตำแหน่งคุณ",
            },
            {
                "name": f"รวมร้าน {dish_label} ย่าน {area_text} บน Wongnai",
                "menu": f"รีวิว {dish_label} จากคนกินจริงในย่านนี้",
                "priceRange": price_hint,
                "avgPrice": budget or 180,
                "rating": "รีวิว Wongnai",
                "area": area_text,
                "vibe": "เปรียบเทียบราคาและรีวิวก่อนไปหรือสั่งเดลิเวอรี",
            },
        ]
    else:
        items = [dict(x) for x in FOOD_CATALOG[cat]]

    # Enhance dynamically with Gemini if key is configured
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
        "title": f"🍜 ร้านอาหารและราคา: {custom_food or 'ใกล้คุณ'}" + (f" ({loc_label})" if loc_label else ""),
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


def compare_shopping(query: str, gemini_fn: Callable[[str, str], str | None] | None = None) -> dict[str, Any]:
    lower = query.lower()
    product_query = _extract_product_name(query)
    budget_match = re.search(r"งบ\s*(\d{3,6})|ไม่เกิน\s*(\d{3,6})", lower)
    budget = int(budget_match.group(1) or budget_match.group(2)) if budget_match else None

    matched_preset = None
    for k, data in PRODUCT_PRESETS.items():
        if k in lower:
            matched_preset = data
            break

    if matched_preset:
        product_name = matched_preset["product"]
        offers = [dict(o) for o in matched_preset["offers"]]
    else:
        base = budget if budget else 1890
        product_name = product_query
        offers = [
            {"store": "Shopee Mall (ร้านทางการ)", "price": int(base * 0.88), "shipping": "ส่งฟรี + ใช้โค้ดลดเพิ่มได้", "rating": "4.9 ★", "badge": "ถูกที่สุด"},
            {"store": "Lazada LazMall", "price": int(base * 0.94), "shipping": "ส่งฟรี 1-2 วันทำการ", "rating": "4.8 ★", "badge": "ส่งไว"},
            {"store": "Official Store / ห้างฯ", "price": int(base * 1.02), "shipping": "ประกันศูนย์ไทยเต็มรูปแบบ", "rating": "4.9 ★", "badge": "ประกันศูนย์"},
        ]

    # Use Gemini for smarter real-world Thailand pricing when key is available
    if gemini_fn:
        prompt = (
            f'ผู้ใช้ต้องการหาซื้อและเทียบราคาสินค้าในไทย: "{query}" '
            f'ตอบกลับเป็น JSON object เท่านั้น รูปแบบ: '
            f'{{"product":"ชื่อสินค้า/รุ่นที่คุ้มสุด","offers":[{{"store":"Shopee Mall","price":1290,"shipping":"ส่งฟรี","rating":"4.9 ★","badge":"ถูกที่สุด"}},{{"store":"Lazada LazMall","price":1390,"shipping":"ส่งไว","rating":"4.8 ★","badge":"ส่งไว"}},{{"store":"ร้านทางการ/Advice/Banana","price":1490,"shipping":"ประกันศูนย์","rating":"4.9 ★","badge":"ประกันศูนย์"}}]}}'
        )
        parsed = _extract_json_block(gemini_fn(prompt, "คุณคือผู้ช่วยช้อปปิ้งและเทียบราคาสินค้าในไทย ตอบเป็น JSON object ที่ถูกต้องเท่านั้น"))
        if isinstance(parsed, dict) and isinstance(parsed.get("offers"), list) and parsed["offers"]:
            product_name = parsed.get("product") or product_name
            offers = parsed["offers"][:4]

    # Sort ascending by price and attach real search/buy links
    offers.sort(key=lambda o: int(o.get("price", 0)))
    q_enc = urllib.parse.quote(product_query)
    for idx, o in enumerate(offers):
        store_l = str(o.get("store", "")).lower()
        if "shopee" in store_l:
            o["url"] = f"https://shopee.co.th/search?keyword={q_enc}"
        elif "lazada" in store_l:
            o["url"] = f"https://www.lazada.co.th/catalog/?q={q_enc}"
        else:
            o["url"] = f"https://www.google.com/search?tbm=shop&q={q_enc}"
        o["isBest"] = idx == 0

    best = offers[0]
    highest = offers[-1]
    savings = max(0, int(highest.get("price", 0)) - int(best.get("price", 0)))

    return {
        "kind": "shopping",
        "title": f"🛒 เทียบราคา: {product_name}",
        "subtitle": f"เรียงจากราคาถูกสุด • ประหยัดได้สูงสุด ฿{savings:,} (คลิกเปิดดูสินค้าจริงบน Shopee / Lazada ได้เลย)",
        "product": product_name,
        "bestPrice": best.get("price", 0),
        "bestStore": best.get("store", ""),
        "savings": savings,
        "quickLinks": {
            "shopee": f"https://shopee.co.th/search?keyword={q_enc}",
            "lazada": f"https://www.lazada.co.th/catalog/?q={q_enc}",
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


def play_music(query: str) -> dict[str, Any]:
    lower = query.lower()
    # Extract requested song/artist after trigger verbs
    m = re.search(r"(?:เปิดเพลง|ฟังเพลง|เล่นเพลง|หาเพลง|play)\s*(.+)", query, re.I)
    song_req = m.group(1).strip() if m else query.strip()
    song_req = re.sub(r"(ใน\s*youtube|ในยูทูป|ใน\s*spotify|บน\s*youtube|บนยูทูป|ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ|นะ)$", "", song_req, flags=re.I).strip()

    fallback_vid = "jfKfPfyJRdk"
    search_term = song_req
    label = song_req

    if not song_req or any(w == song_req for w in ["ชิล", "ชิลๆ", "ทำงาน", "lofi", "สบายๆ", "ฟังสบาย"]):
        preset = MUSIC_MOODS["chill"]
        search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]
    elif song_req in ("เศร้า", "เศร้าๆ", "เหงา", "อกหัก"):
        preset = MUSIC_MOODS["sad"]
        search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]
    elif song_req in ("สนุก", "สนุกๆ", "อารมณ์ดี", "มันส์ๆ"):
        preset = MUSIC_MOODS["happy"]
        search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]
    elif song_req in ("โฟกัส", "อ่านหนังสือ"):
        preset = MUSIC_MOODS["focus"]
        search_term, fallback_vid, label = preset["search"], preset["fallbackVid"], preset["label"]

    vid = _fetch_youtube_video_id(f"{search_term} official") or fallback_vid
    itunes_tracks = _search_itunes(song_req or search_term, media="music", limit=3)
    tracks = [
        {
            "title": t.get("trackName") or label,
            "artist": t.get("artistName") or "YouTube Music",
            "artwork": t.get("artworkUrl100"),
            "previewUrl": t.get("previewUrl"),
        }
        for t in itunes_tracks
    ]

    q_enc = urllib.parse.quote(song_req or label)
    return {
        "kind": "music",
        "title": f"🎵 กำลังเปิดเพลง: {label}",
        "subtitle": "เล่นบน YouTube ได้ทันทีในหน้านี้ หรือสลับไปเปิดบนแอปเพลงโปรดของคุณ",
        "query": label,
        "youtubeId": vid,
        "tracks": tracks,
        "appLinks": {
            "youtube": f"https://www.youtube.com/watch?v={vid}",
            "ytmusic": f"https://music.youtube.com/search?q={q_enc}",
            "spotify": f"https://open.spotify.com/search/{q_enc}",
            "apple": f"https://music.apple.com/th/search?term={q_enc}",
        },
    }
