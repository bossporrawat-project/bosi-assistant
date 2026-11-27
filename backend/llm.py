"""Bosi Thai AI Brain — routes intents and calls Gemini Free Tier or local Ollama when configured."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

from .browser_agent import BosiBrowserAgent
from .config import settings
from .memory import BosiMemoryStore
from .smarthome import SmartHomeController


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

    def _call_gemini(self, user_text: str, system_context: str) -> str | None:
        if not settings.gemini_api_key:
            return None
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        )
        body = {
            "contents": [
                {"parts": [{"text": f"{system_context}\n\nผู้ใช้พูดว่า: {user_text}"}]}
            ]
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (urllib.error.URLError, KeyError, IndexError, ValueError):
            return None

    def _call_ollama(self, user_text: str, system_context: str) -> str | None:
        if not settings.ollama_model:
            return None
        url = f"{settings.ollama_url.rstrip('/')}/api/generate"
        body = {
            "model": settings.ollama_model,
            "prompt": f"{system_context}\n\nผู้ใช้พูดว่า: {user_text}\nBosi:",
            "stream": False,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("response", "").strip() or None
        except (urllib.error.URLError, ValueError):
            return None

    async def process_message(self, raw_text: str) -> dict[str, Any]:
        text = raw_text.strip()
        lower = text.lower()
        prefs = self.store.get_preferences()
        user_name = prefs.get("user_name", settings.default_user_name)

        # 1. Approval or cancellation of pending booking
        if self.agent.pending_booking:
            if re.search(r"(จองเลย|ยืนยัน|ตกลง|โอเค|\bok\b|book|จัดไป|เอาเลย|จ่ายเลย)", lower):
                confirmed = self.agent.approve_pending()
                self.last_emotion = "happy"
                reply = (
                    f"เรียบร้อยครับ! ยืนยันการจอง **{confirmed['title']}** แล้ว (รหัส {confirmed['refCode']})\n"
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

        # 2. Save Memory
        if any(k in lower for k in ["จำไว้", "ฉันชอบ", "ผมชอบ", "ไม่ชอบ"]):
            if "หน้าต่าง" in lower:
                self.store.set_preference("seat_preference", "window")
            elif "ทางเดิน" in lower:
                self.store.set_preference("seat_preference", "aisle")
            else:
                clean_mem = re.sub(r"^จำไว้ว่า\s*", "", text)
                self.store.add_memory(clean_mem, tag="ผู้ใช้สอน")
            self.last_emotion = "happy"
            return {
                "reply": f'จำไว้ให้เรียบร้อยแล้วครับ! ("{text}") คราวหน้าเวลา Bosi ช่วยจองอะไร จะยึดตามนี้ให้นะครับ',
                "emotion": "happy",
                "action": "memory_updated",
                "memories": self.store.list_memories(),
            }

        # 3. Flight Booking
        if any(k in lower for k in ["ตั๋ว", "เครื่องบิน", "เที่ยวบิน", "flight", "บินไป"]):
            draft = await self.agent.search_flights(text)
            self.last_emotion = "idle"
            reply = (
                f"เจอเที่ยวบินคุ้มสุดแล้วครับ!\n"
                f"• {draft['airline']} ({draft['flightNo']}) บินตรง ออก {draft['depart']} น. ({draft['date']})\n"
                f"• Bosi ล็อกที่นั่ง {draft['seat']} ({draft['seatLabelTh']}) ไว้ให้แล้วครับ — "
                f"ที่นั่งตรงกลางถูกกว่า ฿{draft['middleSeatDiscount']} แต่ผมจำได้ว่าคุณไม่ชอบนั่งตรงกลาง\n"
                f"• ยอดรวม ฿{draft['price']:,} — จะให้กด \"จองเลย\" มั้ยครับ?"
            )
            return {
                "reply": reply,
                "emotion": "idle",
                "action": "booking_draft",
                "draft": draft,
            }

        # 4. Hotel Booking
        if any(k in lower for k in ["โรงแรม", "ที่พัก", "hotel"]):
            draft = await self.agent.search_hotels(text)
            self.last_emotion = "idle"
            h = draft["hotels"][0]
            reply = (
                f"เจอโรงแรมน่าพักใน **{draft['city']}** แล้วครับ!\n"
                f"• {h['name']} ({h['rating']})\n"
                f"• {h['room']} • {draft['nights']} คืน รวม ฿{draft['price']:,}\n"
                f"จะให้กดจองเลยมั้ยครับ?"
            )
            return {
                "reply": reply,
                "emotion": "idle",
                "action": "booking_draft",
                "draft": draft,
            }

        # 5. Restaurant Booking
        if any(k in lower for k in ["ร้านอาหาร", "จองโต๊ะ", "กินข้าว", "อาหารญี่ปุ่น"]):
            draft = await self.agent.search_restaurants(text)
            self.last_emotion = "idle"
            reply = (
                f"ล็อกโต๊ะที่ **{draft['restaurant']}** เวลา 19:00 น. สำหรับ {draft['guests']} ท่านไว้ให้แล้วครับ "
                f"(ไม่มีค่ามัดจำ) ยืนยันเลยมั้ยครับ?"
            )
            return {
                "reply": reply,
                "emotion": "idle",
                "action": "booking_draft",
                "draft": draft,
            }

        # 6. Away Mode
        if any(k in lower for k in ["ไม่อยู่บ้าน", "เฝ้าบ้าน", "away", "ไปเที่ยว"]):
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
        if "รดน้ำ" in lower:
            self.smarthome.toggle_device("plant", True)
            self.last_emotion = "happy"
            return {"reply": "เปิดปั๊มรดน้ำต้นไม้และไฟปลูกต้นไม้ให้แล้วครับ 🪴", "emotion": "happy", "action": "smarthome_update", "smarthome": self.smarthome.get_state()}

        # 10. General Thai Chat via Gemini Free Tier or Ollama Local
        mem_lines = "\n".join(f"- {m['text']}" for m in self.store.list_memories())
        sys_prompt = (
            f"คุณคือ Bosi (โบซี่) หุ่นยนต์ AI ตั้งโต๊ะขนาดเล็ก นิสัยน่ารัก เป็นกันเอง "
            f"พูดภาษาไทยสั้นๆ กระชับ 1-3 ประโยค\nความจำเกี่ยวกับ {user_name}:\n{mem_lines}"
        )
        llm_reply = self._call_gemini(text, sys_prompt) or self._call_ollama(text, sys_prompt)
        if llm_reply:
            self.last_emotion = "happy"
            return {"reply": llm_reply, "emotion": "happy", "action": "chat"}

        # 11. Offline Friendly Fallback
        if re.match(r"^(หวัดดี|สวัสดี|โบซี่|โบซี|bosi|hi|hello)", lower):
            self.last_emotion = "happy"
            return {
                "reply": f"สวัสดีครับ {user_name}! ผม **Bosi (โบซี่)** พร้อมช่วยแล้วครับ วันนี้อยากให้ช่วยจองตั๋ว จองโรงแรม หรือเฝ้าบ้านให้ดีครับ?",
                "emotion": "happy",
                "action": "chat",
            }
        if "ชื่ออะไร" in lower:
            self.last_emotion = "happy"
            return {
                "reply": "ผมชื่อ **Bosi (โบซี่)** ครับ เป็นหุ่นยนต์ AI ตั้งโต๊ะผู้ช่วยส่วนตัวของคุณ คุยภาษาไทยได้ จองตั๋วได้ และเฝ้าบ้านแทนตอนไม่อยู่ได้ครับ",
                "emotion": "happy",
                "action": "chat",
            }

        self.last_emotion = "idle"
        return {
            "reply": 'ได้เลยครับ! ลองสั่ง Bosi แบบนี้ดูนะครับ:\n• "จองตั๋วเครื่องบินไปแวนคูเวอร์ เช้าวันศุกร์"\n• "จองโรงแรมเชียงใหม่ 2 คืน"\n• "จองร้านอาหารญี่ปุ่น 2 ที่"\n• "จะไม่อยู่บ้าน 7 วัน เปิดโหมดเฝ้าบ้าน"\n• "จำไว้ว่าฉันชอบริมหน้าต่าง"',
            "emotion": "idle",
            "action": "chat",
        }
