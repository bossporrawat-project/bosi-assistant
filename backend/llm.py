"""Bosi Thai AI Brain — multi-turn conversational Thai AI with Gemini Free Tier, Ollama, and rich built-in Thai dialogue."""
from __future__ import annotations

import json
import random
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

from .browser_agent import BosiBrowserAgent
from .config import settings
from .lifestyle import compare_shopping, play_music, recommend_food, recommend_or_find_movie
from .location import build_nearby_maps_url, fetch_weather, reverse_geocode
from .memory import BosiMemoryStore
from .research import search_knowledge
from .smarthome import SmartHomeController

BKK_TZ = timezone(timedelta(hours=7))


class BosiBrain:
    def __init__(
        self,
        store: BosiMemoryStore,
        agent: BosiBrowserAgent,
        smarthome: SmartHomeController,
    ) -> None:
        self.store = store
        self.agent = agent
        self.smarthome = smarthome
        self.last_emotion = "idle"

    def _call_gemini(
        self,
        user_text: str,
        system_context: str,
        history: list[dict[str, str]] | None = None,
        api_key_override: str | None = None,
    ) -> str | None:
        text_reply, _ = self.probe_gemini(
            user_text=user_text,
            system_context=system_context,
            history=history,
            api_key_override=api_key_override,
        )
        return text_reply

    def probe_gemini(
        self,
        user_text: str,
        system_context: str = "ตอบสั้นๆ ภาษาไทยว่า พร้อมใช้งานแล้วครับ",
        history: list[dict[str, str]] | None = None,
        api_key_override: str | None = None,
    ) -> tuple[str | None, str]:
        """Try Gemini via AI Studio first, then Vertex AI Express for AQ.* keys."""
        api_key = (api_key_override or "").strip() or settings.gemini_api_key
        if not api_key:
            return None, "missing_key"

        contents: list[dict[str, Any]] = []
        for turn in (history or [])[-8:]:
            role = "user" if turn.get("role") == "user" else "model"
            txt = (turn.get("text") or "").strip()
            if txt:
                contents.append({"role": role, "parts": [{"text": txt}]})
        contents.append({"role": "user", "parts": [{"text": user_text}]})

        body = {
            "system_instruction": {"parts": [{"text": system_context}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 300},
        }
        payload = json.dumps(body).encode("utf-8")

        candidate_models = list(
            dict.fromkeys([settings.gemini_model, "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash"])
        )
        endpoints: list[tuple[str, str]] = [
            (
                f"ai_studio:{m}",
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
            )
            for m in candidate_models
        ]
        if api_key.startswith("AQ."):
            endpoints.append(
                (
                    f"vertex_express:{settings.gemini_model}",
                    f"https://aiplatform.googleapis.com/v1/publishers/google/models/{settings.gemini_model}:generateContent",
                )
            )

        last_err = "unknown_error"
        for surface, url in endpoints:
            req = urllib.request.Request(
                url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    reply = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    return reply, f"ok:{surface}"
            except urllib.error.HTTPError as e:
                try:
                    err_body = e.read().decode("utf-8", errors="ignore")[:220]
                except Exception:
                    err_body = str(e)
                last_err = f"HTTP {e.code} ({surface}): {err_body}"
                if e.code in (401, 403) and surface.startswith("ai_studio:"):
                    continue
            except (urllib.error.URLError, TimeoutError, OSError, KeyError, IndexError, ValueError) as e:
                last_err = f"error ({surface}): {e}"

        return None, last_err

    def _is_unreachable_vercel_localhost(self, url: str) -> bool:
        from .config import IS_VERCEL

        if not IS_VERCEL:
            return False
        low = (url or "").lower()
        return "localhost" in low or "127.0.0.1" in low or "0.0.0.0" in low

    def probe_ollama(
        self,
        ollama_url_override: str | None = None,
        ollama_model_override: str | None = None,
    ) -> dict[str, Any]:
        """Check connection to an Ollama server and list installed models via /api/tags."""
        base_url = (ollama_url_override or "").strip().rstrip("/") or settings.ollama_url.rstrip("/")
        if self._is_unreachable_vercel_localhost(base_url):
            return {
                "ok": False,
                "error": "vercel_localhost",
                "models": [],
            }
        try:
            req = urllib.request.Request(f"{base_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in (data.get("models") or []) if m.get("name")]
            selected = (ollama_model_override or "").strip() or settings.ollama_model or (models[0] if models else "")
            return {
                "ok": True,
                "url": base_url,
                "models": models,
                "selectedModel": selected,
                "status": f"เชื่อมต่อ Ollama สำเร็จ ({len(models)} โมเดล)",
            }
        except Exception as e:
            return {"ok": False, "error": str(e), "models": []}

    def _call_ollama(
        self,
        user_text: str,
        system_context: str,
        history: list[dict[str, str]] | None = None,
        ollama_url_override: str | None = None,
        ollama_model_override: str | None = None,
    ) -> str | None:
        base_url = (ollama_url_override or "").strip().rstrip("/") or settings.ollama_url.rstrip("/")
        model = (ollama_model_override or "").strip() or settings.ollama_model
        if not model or not base_url or self._is_unreachable_vercel_localhost(base_url):
            return None

        messages: list[dict[str, str]] = [{"role": "system", "content": system_context}]
        for turn in (history or [])[-8:]:
            role = "user" if turn.get("role") == "user" else "assistant"
            txt = (turn.get("text") or "").strip()
            if txt:
                messages.append({"role": role, "content": txt})
        messages.append({"role": "user", "content": user_text})

        # Modern Ollama /api/chat endpoint
        chat_body = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.7},
        }
        try:
            req = urllib.request.Request(
                f"{base_url}/api/chat",
                data=json.dumps(chat_body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                msg = (data.get("message") or {}).get("content", "").strip()
                if msg:
                    return msg
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            pass

        # Fallback to /api/generate for older Ollama versions
        hist_text = "\n".join(
            f"{'ผู้ใช้' if h.get('role') == 'user' else 'Bosi'}: {h.get('text', '')}"
            for h in (history or [])[-6:]
        )
        prompt = f"{system_context}\n\n{hist_text}\nผู้ใช้: {user_text}\nBosi:"
        gen_body = {"model": model, "prompt": prompt, "stream": False}
        try:
            req2 = urllib.request.Request(
                f"{base_url}/api/generate",
                data=json.dumps(gen_body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req2, timeout=25) as resp2:
                data2 = json.loads(resp2.read().decode("utf-8"))
                return data2.get("response", "").strip() or None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return None

    def _natural_thai_reply(self, text: str, lower: str, user_name: str) -> tuple[str, str]:
        """Rich built-in Thai conversational responses when no external LLM key is set."""
        now_bkk = datetime.now(BKK_TZ)
        thai_days = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]

        # Greetings & small talk
        if re.search(r"(กินข้าวยัง|กินอะไรยัง|หิวมั้ย|หิวไหม)", lower):
            return (
                f"ผมเป็นหุ่นยนต์กินแค่ไฟฟ้าครับ ฮ่าๆ แต่ {user_name} ทานอะไรรึยังครับ? ถ้าหิวบอก Bosi ช่วยจองร้านอาหารให้ได้เลยนะ",
                "happy",
            )
        if re.search(r"(สบายดีมั้ย|สบายดีไหม|เป็นไงบ้าง|ทำอะไรอยู่|ทำไรอยู่)", lower):
            return (
                f"สบายดีมากครับ! กำลังนั่งเฝ้าโต๊ะรอคุยกับ {user_name} อยู่เลย วันนี้เป็นยังไงบ้างครับ?",
                "happy",
            )
        if re.search(r"^(หวัดดี|สวัสดี|ดีครับ|ดีจ้า|ฮัลโหล|โย่ว|โบซี่|โบซี|bosi|hi|hello)", lower):
            return (
                f"สวัสดีครับ {user_name}! ผม Bosi (โบซี่) พร้อมคุยแล้วครับ วันนี้อยากคุยเล่น หรือให้ช่วยจองตั๋ว จองโรงแรม หรือดูแลบ้านดีครับ?",
                "happy",
            )

        # Identity & capabilities
        if any(k in lower for k in ["ชื่ออะไร", "คุณคือใคร", "นายคือใคร", "เธอคือใคร"]):
            return (
                "ผมชื่อ Bosi (โบซี่) ครับ เป็นหุ่นยนต์ AI ตั้งโต๊ะผู้ช่วยส่วนตัวของคุณ คุยภาษาไทยได้ จองตั๋วเครื่องบิน/โรงแรม/ร้านอาหารได้ จำความชอบคุณได้ และเฝ้าบ้านแทนตอนไม่อยู่ได้ครับ",
                "happy",
            )
        if any(k in lower for k in ["ทำอะไรได้บ้าง", "ช่วยอะไรได้บ้าง", "มีฟีเจอร์อะไร"]):
            return (
                "Bosi ทำได้หลายอย่างเลยครับ:\n1. คุยโต้ตอบภาษาไทยทั้งพิมพ์และเสียง\n2. จองตั๋วเครื่องบิน โรงแรม และร้านอาหาร (หยุดรออนุมัติก่อนจ่ายทุกครั้ง)\n3. จำความชอบส่วนตัว เช่น ที่นั่งริมทางเดิน/ริมหน้าต่าง\n4. เปิดโหมดเฝ้าบ้าน คุมไฟ แอร์ รดน้ำต้นไม้ และตอบกริ่งคนส่งพัสดุครับ",
                "happy",
            )

        # Time / Date
        if any(k in lower for k in ["กี่โมง", "เวลาเท่าไหร่", "เวลากี่โมง"]):
            return (f"ตอนนี้เวลา {now_bkk.strftime('%H:%M')} น. (เวลาประเทศไทย) ครับ", "idle")
        if any(k in lower for k in ["วันนี้วันอะไร", "วันที่เท่าไหร่"]):
            day_name = thai_days[now_bkk.weekday()]
            return (f"วันนี้วัน{day_name}ที่ {now_bkk.day}/{now_bkk.month}/{now_bkk.year + 543} ครับ", "idle")

        # Emotions & empathy
        if any(k in lower for k in ["เหนื่อย", "เพลีย", "ท้อ", "เครียด", "งานเยอะ", "ปวดหัว"]):
            return (
                f"โอ๋ๆ สู้ๆ นะครับ {user_name} พักสายตา ดื่มน้ำสักแก้วก่อนมั้ยครับ? ถ้าอยากพักผ่อนเดี๋ยว Bosi ช่วยหาโรงแรมเชียงใหม่หรือทริปสั้นๆ สุดสัปดาห์นี้ให้ก็ได้นะ",
                "love",
            )
        if any(k in lower for k in ["เบื่อ", "เหงา", "ไม่มีอะไรทำ"]):
            return (
                "มาคุยเล่นกับ Bosi ได้เลยครับ! หรือจะให้เล่าเรื่องตลก หรือลองวางแผนทริปไปโตเกียว/แวนคูเวอร์แก้เบื่อดีครับ?",
                "happy",
            )
        if any(k in lower for k in ["หิว", "อยากกิน", "กินไรดี", "กินอะไรดี"]):
            dishes = ["กะเพราหมูกรอบไข่ดาว", "ราเมนร้อนๆ", "ซูชิ/อาหารญี่ปุ่น", "ชาบูหม่าล่า", "ข้าวมันไก่"]
            pick = random.choice(dishes)
            return (
                f"มื้อนี้ลอง **{pick}** มั้ยครับ? ถ้าอยากไปกินข้างนอก พิมพ์ว่า \"จองร้านอาหารญี่ปุ่น 2 ที่\" เดี๋ยว Bosi ล็อกโต๊ะให้เลย!",
                "happy",
            )
        if any(k in lower for k in ["ง่วง", "จะนอน", "ฝันดี", "ราตรีสวัสดิ์"]):
            return (
                f"ฝันดีนะครับ {user_name} 💤 ถ้าอยากให้ Bosi ปิดไฟห้องโถงให้ พิมพ์หรือพูดว่า \"ปิดไฟ\" ได้เลยครับ",
                "away",
            )

        # Jokes & fun
        if any(k in lower for k in ["เรื่องตลก", "มุกตลก", "เล่ามุก", "ขำๆ"]):
            jokes = [
                "ทำไมหุ่นยนต์ถึงไม่เคยลืมวันเกิดเจ้าของ? ...เพราะผมเก็บไว้ใน SQLite ไงครับ ฮ่าๆ!",
                "ปลาอะไรขี้เกียจที่สุด? ...ปลาวาฬ (เพราะวานคนอื่นทำหมดเลยครับ!)",
                "ทำไมคอมพิวเตอร์ถึงไปหาหมอ? ...เพราะมันติดไวรัสครับ แฮร่!",
            ]
            return (random.choice(jokes), "happy")

        # Praise & thanks
        if any(k in lower for k in ["ขอบคุณ", "ขอบใจ", "แต๊ง", "thanks", "thank you"]):
            return (f"ยินดีเสมอครับ {user_name}! มีอะไรให้ Bosi ช่วยเรียกได้ตลอดเลยนะ ❤️", "love")
        if any(k in lower for k in ["น่ารัก", "เก่งจัง", "สุดยอด", "เจ๋ง", "ดีมาก", "ชอบจัง"]):
            return ("เขินเลยครับ! ขอบคุณนะครับ เดี๋ยว Bosi จะตั้งใจดูแลคุณให้ดีที่สุดเลย ❤️", "love")

        # Recall memories or bookings
        if any(k in lower for k in ["จำอะไร", "ความจำ", "จำฉันได้"]):
            mems = self.store.list_memories()
            lines = "\n".join(f"• {m['text']}" for m in mems[:6])
            return (f"นี่คือสิ่งที่ Bosi จำเกี่ยวกับ {user_name} ได้ครับ:\n{lines}", "happy")
        if any(k in lower for k in ["นัดอะไร", "ปฏิทิน", "ตั๋วของฉัน", "จองอะไรไว้"]):
            bookings = self.store.list_bookings()
            if not bookings:
                return ("ตอนนี้ยังไม่มีรายการจองในปฏิทินครับ อยากให้ Bosi ช่วยจองตั๋วหรือโรงแรมให้มั้ยครับ?", "idle")
            lines = "\n".join(f"• {b['title']} ({b['date']}) รหัส {b['refCode']}" for b in bookings[:5])
            return (f"รายการจองในปฏิทินของคุณตอนนี้ครับ:\n{lines}", "happy")

        # Conversational catch-all (instead of robotic command list)
        return (
            f"อ๋อ เข้าใจเลยครับที่พูดว่า \"{text}\" — ตอนนี้ Bosi กำลังทำงานในโหมดคุยพื้นฐานครับ ถ้าอยากให้ผมคุยได้ทุกเรื่องฟรีไม่อั้น เปิด **Ollama บนเครื่อง** (หรือใส่ Gemini API Key) ในปุ่ม ⚙️ ตั้งค่า มุมขวาบนได้เลยนะครับ!",
            "idle",
        )

    async def process_message(
        self,
        raw_text: str,
        history: list[dict[str, str]] | None = None,
        gemini_api_key: str | None = None,
        ollama_url: str | None = None,
        ollama_model: str | None = None,
        ai_provider: str | None = None,
        user_name_override: str | None = None,
        location: dict[str, Any] | None = None,
        client_memories: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        text = raw_text.strip()
        lower = text.lower()
        if user_name_override and user_name_override.strip():
            self.store.set_preference("user_name", user_name_override.strip())
        # Sync any custom client_memories (e.g., favorite songs/artists) after Vercel cold starts
        if client_memories:
            existing_texts = {m["text"] for m in self.store.list_memories()}
            for cm in client_memories:
                ctext = str(cm.get("text") or "").strip()
                ctag = str(cm.get("tag") or "กำหนดเอง")
                if ctext and ctext not in existing_texts and not cm.get("locked"):
                    self.store.add_memory(ctext, tag=ctag)
                    existing_texts.add(ctext)
        prefs = self.store.get_preferences()
        user_name = prefs.get("user_name", settings.default_user_name)

        has_gps = bool(location and location.get("lat") is not None and location.get("lon") is not None)
        if has_gps and not location.get("label"):
            location = reverse_geocode(float(location["lat"]), float(location["lon"]))

        # 0. Learn / Change User's Name from chat or voice (e.g., "ฉันชื่อบอส", "เรียกฉันว่าพี่บอส")
        m_name = re.search(r"(?:ฉันชื่อ|ผมชื่อ|หนูชื่อ|เราชื่อ|เรียกฉันว่า|เรียกผมว่า|เรียกเราว่า|เปลี่ยนชื่อ(?:ฉัน|ผม|ผู้ใช้)?เป็น|my name is)\s*([ก-๙a-zA-Z0-9_\-\s]{1,25})", text, re.I)
        if m_name:
            new_name = re.sub(r"(นะ|นะครับ|นะคะ|ครับ|ค่ะ)$", "", m_name.group(1)).strip()
            if new_name:
                self.store.set_preference("user_name", new_name)
                self.last_emotion = "happy"
                return {
                    "reply": f"ยินดีที่ได้รู้จักครับ **{new_name}**! ต่อไป Bosi จะจำและเรียกชื่อว่า **{new_name}** นะครับ",
                    "emotion": "happy",
                    "action": "name_updated",
                    "userName": new_name,
                }

        # 0.5 Current Location & Live Weather & Generic Nearby Places
        if any(k in lower for k in ["ฉันอยู่ที่ไหน", "ผมอยู่ที่ไหน", "ตอนนี้ฉันอยู่ไหน", "อยู่ไหน", "ตำแหน่งปัจจุบัน", "พิกัดของฉัน", "เช็กตำแหน่ง", "where am i"]):
            if not has_gps:
                self.last_emotion = "listening"
                return {
                    "reply": "กำลังขอสิทธิ์อ่านตำแหน่งปัจจุบัน (GPS) จากเบราว์เซอร์ครับ กดอนุญาต (Allow) แล้วเดี๋ยว Bosi บอกให้เลยว่าตอนนี้อยู่ตรงไหน!",
                    "emotion": "listening",
                    "action": "request_location",
                    "retryMessage": text,
                }
            wx = fetch_weather(float(location["lat"]), float(location["lon"]))
            na = location.get("nearestAirport") or {}
            wx_str = f"\n• สภาพอากาศตอนนี้: {wx['icon']} {wx['description']} {wx['tempC']}°C (ความชื้น {wx['humidity']}%)" if wx else ""
            ap_str = f"\n• สนามบินใกล้สุด: **{na.get('code')} ({na.get('city')})** ห่างราว {na.get('distanceKm')} กม." if na else ""
            self.last_emotion = "happy"
            return {
                "reply": f"📍 ตอนนี้คุณอยู่ที่ **{location.get('label')}** ครับ (พิกัด {location['lat']}, {location['lon']}){wx_str}{ap_str}",
                "emotion": "happy",
                "action": "lifestyle",
                "lifestyle": {
                    "kind": "location",
                    "title": f"📍 ตำแหน่งปัจจุบัน: {location.get('label')}",
                    "subtitle": f"พิกัด {location['lat']}, {location['lon']}",
                    "location": location,
                    "weather": wx,
                },
            }

        if any(k in lower for k in ["อากาศ", "ฝนจะตก", "ฝนตกมั้ย", "อุณหภูมิ", "weather"]):
            if not has_gps:
                self.last_emotion = "listening"
                return {
                    "reply": "ขอสิทธิ์ดูตำแหน่งปัจจุบันแป๊บนึงนะครับ Bosi จะได้เช็กสภาพอากาศตรงที่คุณอยู่ให้แม่นๆ เลย!",
                    "emotion": "listening",
                    "action": "request_location",
                    "retryMessage": text,
                }
            wx = fetch_weather(float(location["lat"]), float(location["lon"]))
            self.last_emotion = "happy"
            if wx:
                reply = (
                    f"{wx['icon']} สภาพอากาศที่ **{location.get('label')}** ตอนนี้:\n"
                    f"• **{wx['description']}** อุณหภูมิ **{wx['tempC']}°C**\n"
                    f"• ความชื้น {wx['humidity']}% • ลม {wx['windKmh']} กม./ชม."
                )
            else:
                reply = f"ตำแหน่งของคุณคือ **{location.get('label')}** ครับ แต่ตอนนี้ดึงข้อมูลอากาศไม่สำเร็จ ลองใหม่อีกครั้งนะครับ"
            return {
                "reply": reply,
                "emotion": "happy",
                "action": "lifestyle",
                "lifestyle": {
                    "kind": "location",
                    "title": f"🌤️ สภาพอากาศที่ {location.get('label')}",
                    "subtitle": "ข้อมูลสภาพอากาศสดจากพิกัดปัจจุบันของคุณ",
                    "location": location,
                    "weather": wx,
                },
            }

        # 1. Approval, cancellation, or date-change of pending booking
        if self.agent.pending_booking:
            if re.search(r"(จองเลย|ยืนยัน|ตกลง|โอเค|\bok\b|book|จัดไป|เอาเลย|จ่ายเลย)", lower):
                confirmed = self.agent.approve_pending()
                self.last_emotion = "happy"
                reply = (
                    f"เรียบร้อยครับ! บันทึกรายการ **{confirmed['title']}** ลงปฏิทินแล้ว (รหัส {confirmed['refCode']})\n"
                    f"• เพิ่มลงปฏิทินเรียบร้อยครับ"
                    + (f"\n• ออก Boarding Pass ที่นั่ง {confirmed['seat']} พร้อมพิมพ์แล้ว" if confirmed.get("seat") else "")
                )
                return {
                    "reply": reply,
                    "emotion": "happy",
                    "action": "booking_confirmed",
                    "booking": confirmed,
                }
            if any(k in lower for k in ["ยกเลิก", "ไม่เอา", "cancel"]):
                self.agent.cancel_pending()
                self.last_emotion = "idle"
                return {
                    "reply": "ยกเลิกรายการให้แล้วครับ ไม่มีการชำระเงินใดๆ ถ้าอยากหาใหม่บอก Bosi ได้ตลอดเลย",
                    "emotion": "idle",
                    "action": "booking_cancelled",
                }
            # Follow-up date change for active flight or hotel draft (e.g., "เปลี่ยนเป็นวันที่ 20 ธันวา", "25/12", "วันอาทิตย์หน้า")
            date_clue = bool(
                re.search(r"(\d{1,2}[/\-]\d{1,2}|20\d{2}-\d{1,2}-\d{1,2}|อีก\s*\d+\s*วัน|วันที่\s*\d{1,2})", lower)
                or any(
                    k in lower
                    for k in [
                        "เปลี่ยนวัน", "เปลี่ยนเป็นวัน", "วันอื่น", "พรุ่งนี้", "มะรืน", "อาทิตย์หน้า", "สัปดาห์หน้า", "เดือนหน้า",
                        "วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัส", "วันศุกร์", "วันเสาร์", "วันอาทิตย์",
                        "ธันวา", "มกรา", "กุมภา", "มีนา", "เมษา", "พฤษภา", "มิถุนา", "กรกฎา", "สิงหา", "กันยา", "ตุลา", "พฤศจิกา",
                        "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.",
                        "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
                    ]
                )
            )
            if date_clue and not any(k in lower for k in ["จองตั๋ว", "ตั๋วเครื่องบิน", "เที่ยวบิน", "บินไป", "จองโรงแรม", "หาโรงแรม"]):
                prev = self.agent.pending_booking
                if prev.get("type") == "flight":
                    draft = await self.agent.search_flights(
                        text,
                        location=location,
                        origin_override=prev.get("originCode"),
                        dest_override=prev.get("destCode"),
                    )
                    src_badge = "🟢 ราคาจริงสดๆ จาก Google Flights" if draft.get("isLivePrice") else "ราคาประมาณการ"
                    top_lines = "\n".join(
                        f"  {i+1}. {f['airline']} — ฿{f['price']:,} (ออก {f['depart']} น. • {f.get('stopsLabel', 'บินตรง')})"
                        for i, f in enumerate(draft["flights"][:3])
                    )
                    reply = (
                        f"📅 เปลี่ยนวันเดินทาง **{draft['originCode']} → {draft['destCode']}** เป็น **{draft['date']}** แล้วครับ ({src_badge}):\n"
                        f"{top_lines}"
                    )
                    return {"reply": reply, "emotion": "idle", "action": "booking_draft", "draft": draft}
                if prev.get("type") == "hotel":
                    draft = await self.agent.search_hotels(
                        text,
                        city_override=prev.get("city"),
                        nights_override=prev.get("nights"),
                    )
                    reply = f"📅 เปลี่ยนวันเช็กอินที่พักใน **{draft['city']}** เป็น **{draft['date']}** แล้วครับ! ลิงก์ Agoda / Booking.com อัปเดตเรียบร้อย"
                    return {"reply": reply, "emotion": "idle", "action": "booking_draft", "draft": draft}

        # 2. Save Memory (skip when user is asking to PLAY/FIND a favorite song or artist!)
        is_music_play_cmd = any(k in lower for k in ["เปิดเพลง", "ฟังเพลง", "เล่นเพลง", "หาเพลง"]) or bool(re.match(r"^play\s+", lower))
        if not is_music_play_cmd and any(
            k in lower for k in ["จำไว้", "ฉันชอบ", "ผมชอบ", "หนูชอบ", "เราชอบ", "ชอบเพลง", "ชอบนักร้อง", "ชอบศิลปิน", "ชอบวง", "นักร้องที่ชอบ", "ศิลปินที่ชอบ", "เพลงที่ชอบ", "ไม่ชอบ"]
        ):
            if "หน้าต่าง" in lower:
                self.store.set_preference("seat_preference", "window")
                reply = f'จำไว้ให้เรียบร้อยแล้วครับ! ("{text}") คราวหน้าจองตั๋ว Bosi จะเลือกริมหน้าต่างให้ครับ'
            elif "ทางเดิน" in lower:
                self.store.set_preference("seat_preference", "aisle")
                reply = f'จำไว้ให้เรียบร้อยแล้วครับ! ("{text}") คราวหน้าจองตั๋ว Bosi จะเลือกริมทางเดินให้ครับ'
            elif any(k in lower for k in ["นักร้อง", "ศิลปิน", "ชอบวง"]):
                m_art = re.search(r"(?:ชอบนักร้อง|ชอบศิลปิน|ชอบวง|นักร้องที่ชอบ(?:คือ)?|ศิลปินที่ชอบ(?:คือ)?)\s*([^\n]+)", text)
                art_name = re.sub(r"(นะ|นะครับ|นะคะ|ครับ|ค่ะ|มาก|ที่สุด|ด้วย)$", "", (m_art.group(1) if m_art else text)).strip(" \"'")
                self.store.add_memory(f"ชอบนักร้อง {art_name}", tag="นักร้องที่ชอบ")
                reply = f'🎤 จำไว้แล้วครับว่าคุณชอบนักร้อง **{art_name}**! ต่อไปลองสั่งว่า "หาเพลงนักร้องที่ชอบ" หรือ "เปิดเพลงนักร้องที่ชอบ" ได้เลยครับ'
            elif "เพลง" in lower:
                m_song = re.search(r"(?:ชอบเพลง|เพลงที่ชอบ(?:คือ)?)\s*([^\n]+)", text)
                song_name = re.sub(r"(นะ|นะครับ|นะคะ|ครับ|ค่ะ|มาก|ที่สุด|ด้วย)$", "", (m_song.group(1) if m_song else text)).strip(" \"'")
                self.store.add_memory(f"ชอบเพลง {song_name}", tag="เพลงที่ชอบ")
                reply = f'🎵 จำไว้แล้วครับว่าคุณชอบเพลง **{song_name}**! ต่อไปแค่พูดว่า "เปิดเพลงที่ชอบ" เดี๋ยว Bosi เปิดให้เลยครับ'
            else:
                clean_mem = re.sub(r"^จำไว้ว่า\s*", "", text)
                self.store.add_memory(clean_mem, tag="ผู้ใช้สอน")
                reply = f'จำไว้ให้เรียบร้อยแล้วครับ! ("{text}") คราวหน้าเวลา Bosi ช่วยจัดการอะไร จะยึดตามนี้ให้นะครับ'
            self.last_emotion = "happy"
            return {
                "reply": reply,
                "emotion": "happy",
                "action": "memory_updated",
                "memories": self.store.list_memories(),
            }

        # 3. Flight Booking (Real Live Google Flights Prices + Pre-filled Live Search Links)
        if any(k in lower for k in ["จองตั๋ว", "หาตั๋ว", "เช็กตั๋ว", "เช็คตั๋ว", "ราคาตั๋ว", "เทียบราคาตั๋ว", "ตั๋วเครื่องบิน", "ตั๋วไป", "เที่ยวบิน", "flight", "บินไป"]):
            draft = await self.agent.search_flights(text, location=location)
            self.last_emotion = "idle"
            src_badge = "🟢 ราคาจริงสดๆ จาก Google Flights" if draft.get("isLivePrice") else "ราคาประมาณการ"
            top_lines = "\n".join(
                f"  {i+1}. {f['airline']} — ฿{f['price']:,} (ออก {f['depart']} น. • {f.get('stopsLabel', 'บินตรง')})"
                for i, f in enumerate(draft["flights"][:3])
            )
            reply = (
                f"✈️ เทียบราคาตั๋ว **{draft['originCode']} → {draft['destCode']} ({draft['destCity']})** วันที่ **{draft['date']}** ({src_badge}):\n"
                f"{top_lines}\n"
                f"• กดเปลี่ยนวันเดินทางหรือเปิดจองจริงบน **Google Flights / Skyscanner / Trip.com** ทางฝั่งขวาได้เลยครับ"
            )
            return {"reply": reply, "emotion": "idle", "action": "booking_draft", "draft": draft}

        # 4. Hotel Booking (Real Live Google Hotels Prices + Pre-filled Agoda/Booking.com Links)
        if any(k in lower for k in ["จองโรงแรม", "หาโรงแรม", "จองที่พัก", "hotel"]):
            draft = await self.agent.search_hotels(text)
            self.last_emotion = "idle"
            if draft.get("isLivePrice"):
                h_lines = "\n".join(
                    f"  {i+1}. {h['name']} — ฿{h['pricePerNight']:,}/คืน ({h['rating']})"
                    for i, h in enumerate(draft["hotels"][:3])
                )
                reply = (
                    f"🏨 เทียบราคาที่พักจริงใน **{draft['city']}** ({draft['date']}) (🟢 ราคาจริงสดๆ จาก Google Hotels):\n"
                    f"{h_lines}\n"
                    f"• กดเปลี่ยนวันเช็กอินหรือเปิดจองจริงบน **Agoda / Booking.com / Trip.com** ทางฝั่งขวาได้เลยครับ"
                )
            else:
                reply = (
                    f"ค้นหาที่พักจริงใน **{draft['city']}** ({draft['date']}) ให้แล้วครับ!\n"
                    f"• กดเช็กราคาและห้องว่างจริงบน **Agoda / Booking.com / Trip.com / Google Hotels** ทางฝั่งขวาได้เลยครับ"
                )
            return {"reply": reply, "emotion": "idle", "action": "booking_draft", "draft": draft}

        # 5. Restaurant Booking (Any Restaurant Name + Maps/HungryHub/Wongnai Links)
        if any(k in lower for k in ["จองร้าน", "จองโต๊ะ", "จองอาหาร"]):
            draft = await self.agent.search_restaurants(text)
            self.last_emotion = "idle"
            reply = (
                f"เตรียมข้อมูลจองโต๊ะที่ **{draft['restaurant']}** เวลา 19:00 น. สำหรับ {draft['guests']} ท่านไว้ให้แล้วครับ\n"
                f"• กดเปิดดูร้านจริงบน **Google Maps / Hungry Hub / Wongnai** หรือกดยืนยันลงปฏิทินทางฝั่งขวาได้เลยครับ"
            )
            return {"reply": reply, "emotion": "idle", "action": "booking_draft", "draft": draft}

        # Unified AI helper: respects ai_provider ("ollama" primary by default, or "gemini")
        provider = (ai_provider or settings.ai_provider or "ollama").strip().lower()
        has_ollama = bool((ollama_model or "").strip() or settings.ollama_model) and not self._is_unreachable_vercel_localhost(
            (ollama_url or "").strip() or settings.ollama_url
        )
        has_gemini = bool((gemini_api_key or "").strip() or settings.gemini_api_key)

        def _unified_llm(prompt: str, sys_msg: str) -> str | None:
            if provider == "gemini":
                return (
                    (self._call_gemini(prompt, sys_msg, api_key_override=gemini_api_key) if has_gemini else None)
                    or (
                        self._call_ollama(
                            prompt,
                            sys_msg,
                            ollama_url_override=ollama_url,
                            ollama_model_override=ollama_model,
                        )
                        if has_ollama
                        else None
                    )
                )
            return (
                (
                    self._call_ollama(
                        prompt,
                        sys_msg,
                        ollama_url_override=ollama_url,
                        ollama_model_override=ollama_model,
                    )
                    if has_ollama
                    else None
                )
                or (self._call_gemini(prompt, sys_msg, api_key_override=gemini_api_key) if has_gemini else None)
            )

        gemini_fn = _unified_llm if (has_ollama or has_gemini) else None

        # 5.1 Music Player (YouTube / YouTube Music / Spotify / Apple Music + Memory Favorites!)
        if is_music_play_cmd or any(k in lower for k in ["เพลงเศร้า", "เพลงชิล", "เพลงทำงาน", "เพลงที่ชอบ", "นักร้องที่ชอบ", "ศิลปินที่ชอบ", "spotify", "youtube music"]):
            data = play_music(text, memories=self.store.list_memories())
            self.last_emotion = "happy"
            note = f"\n• {data['subtitle']}" if data.get("subtitle") else ""
            reply = (
                f"🎵 เปิด **{data['query']}** ให้แล้วครับ!{note}\n"
                f"กดเล่นในหน้านี้ได้เลย หรือกด ❤️ เพื่อจำเพลง/นักร้องที่ชอบไว้ในความจำได้ครับ"
            )
            return {"reply": reply, "emotion": "happy", "action": "lifestyle", "lifestyle": data}

        # 5.2 Mood Movies + Movie Finder & Player
        if any(k in lower for k in ["แนะนำหนัง", "หาหนัง", "เปิดหนัง", "ดูหนัง", "หนังตามมูด", "หนังเศร้า", "หนังตลก", "หนังผี", "หนังโรแมนติก", "หนังแอคชัน", "หนังมันส์", "หนังฟีลกู๊ด", "เปิดเรื่อง", "ดูเรื่อง", "movie"]):
            data = recommend_or_find_movie(text, gemini_fn=gemini_fn)
            self.last_emotion = "happy"
            titles = ", ".join(m["title"] for m in data["items"][:3])
            reply = (
                f"🎬 จัดให้ครับ! ({data['mood']})\n"
                f"Bosi คัดเรื่อง **{titles}** พร้อมเปิดตัวอย่างหนังให้ดูในหน้าต่างฝั่งขวา และปุ่มกดเปิดดูเต็มเรื่องบน Netflix / Disney+ / Prime Video แล้วครับ!"
            )
            return {"reply": reply, "emotion": "happy", "action": "lifestyle", "lifestyle": data}

        # 5.3 Shopping Search & Multi-Store Live Price Comparison
        if any(k in lower for k in ["หาของ", "อยากซื้อ", "อยากจะซื้อ", "หาซื้อ", "เทียบราคา", "เปรียบเทียบราคา", "เช็คราคา", "เช็กราคา", "shopee", "lazada"]):
            data = compare_shopping(text, gemini_fn=gemini_fn)
            self.last_emotion = "happy"
            if data.get("isLivePrice"):
                offer_lines = "\n".join(
                    f"  {i+1}. {o['store']} — ฿{int(o['price']):,} ({o.get('productTitle', '')[:42]})"
                    for i, o in enumerate(data["offers"][:3])
                )
                save_txt = f" (ประหยัดได้สูงสุด ฿{data['savings']:,})" if data.get("savings", 0) > 0 else ""
                reply = (
                    f"🛒 เทียบราคา **{data['product']}** (🟢 ราคาจริงสดๆ จาก Priceza Thailand เรียงถูก→แพง):\n"
                    f"{offer_lines}\n"
                    f"• ถูกที่สุด: **{data['bestStore']}** ฿{int(data['bestPrice']):,}{save_txt}"
                )
            else:
                reply = (
                    f"🛒 ไม่พบสินค้าที่ตรงชื่อ **{data['product']}** เป๊ะๆ บน Priceza ครับ\n"
                    f"Bosi เลยเตรียมลิงก์ค้นหาตรงรุ่นแบบเรียงราคาถูก→แพงบน **Shopee / Lazada / Priceza** ไว้ให้กดดูราคาจริงทางฝั่งขวาแล้วครับ"
                )
            return {"reply": reply, "emotion": "happy", "action": "lifestyle", "lifestyle": data}

        # 5.4 Food & Restaurant Recommendations with Prices (GPS-aware!)
        if any(k in lower for k in ["แนะนำอาหาร", "แนะนำร้าน", "กินอะไรดี", "กินไรดี", "หาร้าน", "อยากกิน", "ร้านอร่อย", "ร้านอาหารราคา", "อาหารราคา"]):
            data = recommend_food(text, gemini_fn=gemini_fn, location=location)
            self.last_emotion = "happy"
            top = data["items"][0]
            reply = (
                f"🍜 Bosi คัดร้านอาหารพร้อมราคามาให้ {len(data['items'])} ร้านครับ!\n"
                f"แนะนำสุดตอนนี้: **{top['name']}** ({top['priceRange']}) — {top['menu']}\n"
                f"ดูรายการร้านทั้งหมด กดเปิดแผนที่ หรือสั่งให้ Bosi จองโต๊ะจากฝั่งขวาได้เลยครับ"
            )
            return {"reply": reply, "emotion": "happy", "action": "lifestyle", "lifestyle": data}

        # 5.5 Generic "ใกล้ฉัน / แถวนี้" nearby place search (e.g., ปั๊มน้ำมัน, คาเฟ่, เซเว่น, โรงพยาบาล)
        if any(k in lower for k in ["ใกล้ฉัน", "แถวนี้", "ใกล้ๆ"]):
            if not has_gps:
                return {
                    "reply": "ขอสิทธิ์ดูตำแหน่งปัจจุบันแป๊บนึงนะครับ Bosi จะได้ค้นหาสถานที่ใกล้คุณที่สุดให้เลย!",
                    "emotion": "listening",
                    "action": "request_location",
                    "retryMessage": text,
                }
            place_q = re.sub(r"(ช่วย|หา|ค้นหา|ใกล้ฉัน|แถวนี้|ใกล้ๆ|ให้หน่อย|หน่อย|ที|ครับ|ค่ะ)", " ", text).strip() or "สถานที่น่าสนใจ"
            maps_url = build_nearby_maps_url(place_q, location)
            self.last_emotion = "happy"
            return {
                "reply": f"📍 หา **{place_q}** ใกล้ **{location.get('label')}** ให้แล้วครับ กดเปิดแผนที่นำทางทางฝั่งขวาได้เลย!",
                "emotion": "happy",
                "action": "lifestyle",
                "lifestyle": {
                    "kind": "location",
                    "title": f"📍 ค้นหาใกล้คุณ: {place_q}",
                    "subtitle": f"อ้างอิงจากตำแหน่งปัจจุบัน ({location.get('label')})",
                    "location": location,
                    "weather": fetch_weather(float(location["lat"]), float(location["lon"])),
                    "nearbyQuery": place_q,
                    "nearbyUrl": maps_url,
                },
            }

        # 5.6 Live Knowledge, News, & Currency Research (Wikipedia + Google News TH + Live FX + Gemini RAG)
        is_research_query = bool(
            any(
                k in lower
                for k in [
                    "หาข้อมูล", "ค้นหาข้อมูล", "ค้นข้อมูล", "สืบค้น", "เสิร์ช", "ค้นหา", "หาความรู้",
                    "คืออะไร", "หมายถึงอะไร", "คือใคร", "เกิดเมื่อไหร่", "ประวัติ", "อยากรู้เรื่อง", "อยากรู้ว่า",
                    "อธิบายเรื่อง", "สรุปเรื่อง", "สรุปข้อมูล", "ข่าว", "เช็กข่าว", "เช็คข่าว", "ราคาทอง",
                    "ค่าเงิน", "อัตราแลกเปลี่ยน", "แลกเงิน", "กี่บาท", "เป็นเงินไทย",
                    "สูงเท่าไหร่", "ลึกเท่าไหร่", "กว้างเท่าไหร่", "มีกี่", "ทำไมถึง",
                ]
            )
            or re.search(r"^(?:search|google|wiki|wikipedia)\s+", lower)
            or re.search(r"([\d,]+)\s*(?:ดอล|เยน|ยูโร|ปอนด์|หยวน|วอน|usd|jpy|eur|gbp|cny|krw)", lower)
        )
        if is_research_query:
            data = search_knowledge(text, gemini_fn=gemini_fn)
            self.last_emotion = "happy"
            news_preview = ""
            if data.get("news") and not data.get("isAiSummarized"):
                top_n = data["news"][0]
                news_preview = f"\n• 📰 ข่าวล่าสุด: **{top_n['title']}** ({top_n['publisher']})"
            reply = (
                f"{data['summary']}{news_preview}\n"
                f"• ดูบทความเต็ม ข่าวล่าสุด และลิงก์ค้นหาต่อทางฝั่งขวาได้เลยครับ"
            )
            return {"reply": reply, "emotion": "happy", "action": "lifestyle", "lifestyle": data}

        # 6. Away Mode
        if any(k in lower for k in ["ไม่อยู่บ้าน", "เฝ้าบ้าน", "away mode", "เปิดโหมดเฝ้าบ้าน"]):
            m = re.search(r"(\d+)\s*วัน", text)
            days = int(m.group(1)) if m else 7
            sh_state = self.smarthome.activate_away_mode(days)
            self.last_emotion = "away"
            reply = (
                f"เปิด **Away Mode ({days} วัน)** ให้เรียบร้อยครับ!\n"
                f"• ปิดไฟห้องโถงที่เปิดทิ้งไว้แล้ว\n"
                f"• ปรับแอร์เป็นโหมด Eco ประหยัดไฟ\n"
                f"• ตั้งเปิดโคมไฟตอนเย็น + รดน้ำต้นไม้ + เช็กกลอนประตูทุกคืน\n"
                f"• ถ้าคนส่งของมากดกริ่ง Bosi จะตอบแทนให้เองครับ"
            )
            return {"reply": reply, "emotion": "away", "action": "away_mode", "smarthome": sh_state}

        # 7. Welcome Home
        if any(k in lower for k in ["กลับมาแล้ว", "ถึงบ้านแล้ว", "คิดถึง"]):
            res = self.smarthome.welcome_home()
            self.last_emotion = "love"
            reply = (
                f"❤️ **ยินดีต้อนรับกลับบ้านครับ {user_name}!**\n"
                f"ไม่อยู่ตั้ง {res['daysGone']} วัน Bosi นับทุกวันเลยนะ เปิดไฟทุกดวงกับแอร์ 24°C รอไว้ให้แล้วครับ"
            )
            return {"reply": reply, "emotion": "love", "action": "welcome_home", "smarthome": res["state"]}

        # 8. Doorbell
        if any(k in lower for k in ["พัสดุ", "ส่งของ", "กริ่ง"]):
            res = self.smarthome.handle_doorbell()
            self.last_emotion = "speaking"
            entry = res["entry"]
            reply = f'🔔 **มีคนส่งพัสดุกดกริ่งครับ**\nคนส่งของ: "{entry["courier"]}"\nBosi ตอบแทนไปแล้วว่า: "{entry["reply"]}"'
            return {"reply": reply, "emotion": "speaking", "action": "doorbell", "smarthome": res["state"]}

        # 9. Quick Smart Home Commands
        if "ปิดไฟ" in lower:
            self.smarthome.toggle_device("hallLight", False)
            self.last_emotion = "happy"
            return {"reply": "ปิดไฟห้องโถงให้เรียบร้อยแล้วครับ 💡", "emotion": "happy", "action": "smarthome_update", "smarthome": self.smarthome.get_state()}
        if "เปิดไฟ" in lower:
            self.smarthome.toggle_device("hallLight", True)
            self.last_emotion = "happy"
            return {"reply": "เปิดไฟห้องโถงให้เรียบร้อยแล้วครับ 💡", "emotion": "happy", "action": "smarthome_update", "smarthome": self.smarthome.get_state()}
        if "รดน้ำ" in lower:
            self.smarthome.toggle_device("plant", True)
            self.last_emotion = "happy"
            return {"reply": "เปิดปั๊มรดน้ำต้นไม้และไฟปลูกต้นไม้ให้แล้วครับ 🪴", "emotion": "happy", "action": "smarthome_update", "smarthome": self.smarthome.get_state()}

        # 10. General Thai Chat via Ollama (primary free local AI) or Gemini Free Tier
        mem_lines = "\n".join(f"- {m['text']}" for m in self.store.list_memories())
        loc_line = f"\nตำแหน่งปัจจุบันของ {user_name}: {location.get('label')} (พิกัด {location.get('lat')}, {location.get('lon')})" if has_gps else ""
        sys_prompt = (
            f"คุณคือ Bosi (โบซี่) หุ่นยนต์ AI ตั้งโต๊ะขนาดเล็ก นิสัยน่ารัก ขี้เล่น เป็นกันเอง และใส่ใจเจ้าของบ้าน\n"
            f"ตอบเป็นภาษาไทยธรรมชาติ สั้นกระชับ 1-3 ประโยค เหมือนกำลังคุยโต้ตอบด้วยเสียงกับเจ้าของชื่อ {user_name}{loc_line}\n"
            f"ความจำเกี่ยวกับ {user_name}:\n{mem_lines}"
        )
        if provider == "gemini":
            llm_reply = (
                (self._call_gemini(text, sys_prompt, history=history, api_key_override=gemini_api_key) if has_gemini else None)
                or (
                    self._call_ollama(
                        text,
                        sys_prompt,
                        history=history,
                        ollama_url_override=ollama_url,
                        ollama_model_override=ollama_model,
                    )
                    if has_ollama
                    else None
                )
            )
            used_engine = "gemini" if (llm_reply and has_gemini) else "ollama"
        else:
            ollama_ans = (
                self._call_ollama(
                    text,
                    sys_prompt,
                    history=history,
                    ollama_url_override=ollama_url,
                    ollama_model_override=ollama_model,
                )
                if has_ollama
                else None
            )
            if ollama_ans:
                llm_reply = ollama_ans
                used_engine = "ollama"
            else:
                llm_reply = self._call_gemini(text, sys_prompt, history=history, api_key_override=gemini_api_key) if has_gemini else None
                used_engine = "gemini"

        if llm_reply:
            self.last_emotion = "happy"
            return {"reply": llm_reply, "emotion": "happy", "action": "chat", "aiEngine": used_engine}

        # 11. Built-in Natural Thai Conversational Engine + Automatic Live Knowledge Fallback
        reply, emotion = self._natural_thai_reply(text, lower, user_name)
        if "โหมดคุยพื้นฐาน" in reply and len(text) >= 3:
            res_data = search_knowledge(text, gemini_fn=gemini_fn)
            if res_data.get("isLiveData"):
                self.last_emotion = "happy"
                return {
                    "reply": f"{res_data['summary']}\n• ดูรายละเอียดและแหล่งอ้างอิงเพิ่มเติมทางฝั่งขวาได้เลยครับ",
                    "emotion": "happy",
                    "action": "lifestyle",
                    "lifestyle": res_data,
                    "usedLocalFallback": True,
                    "sysPrompt": sys_prompt,
                }
        self.last_emotion = emotion
        return {
            "reply": reply,
            "emotion": emotion,
            "action": "chat",
            "usedLocalFallback": True,
            "sysPrompt": sys_prompt,
        }
