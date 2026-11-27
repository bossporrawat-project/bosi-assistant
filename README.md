# Bosi (โบซี่) — หุ่นยนต์ AI ตั้งโต๊ะภาษาไทย (ฟรี 100%)

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https://github.com/bossporrawat-project/bosi-assistant&project-name=bosi-assistant&repository-name=bosi-assistant)

โปรเจกต์ผู้ช่วยหุ่นยนต์ AI ตั้งโต๊ะแบบครบวงจรที่คุยภาษาไทยได้ จองตั๋ว/โรงแรม/ร้านอาหารผ่าน Browser Agent แบบขออนุมัติก่อนจ่ายเงิน เก็บความจำส่วนตัว และควบคุมบ้านอัจฉริยะ (Away Mode + กริ่งตอบคนส่งพัสดุ) ผ่าน Home Assistant

## วิธี Deploy ขึ้น Vercel (ฟรี 1 คลิก)

1. กดปุ่ม **Deploy with Vercel** ด้านบน (หรือเข้า [vercel.com/new](https://vercel.com/new) แล้วเลือก Import repo `bossporrawat-project/bosi-assistant`)
2. *(ไม่บังคับ)* ถ้าอยากให้ Bosi คุยทั่วไปฉลาดขึ้นหรือคุมบ้านจริง สามารถเพิ่ม Environment Variables ใน Vercel ได้:
   - `GEMINI_API_KEY` — ขอฟรีได้ที่ Google AI Studio
   - `HOME_ASSISTANT_URL` และ `HOME_ASSISTANT_TOKEN` — สำหรับเชื่อม Home Assistant
3. กด **Deploy** รอประมาณ 30 วินาทีก็พร้อมใช้งานผ่านลิงก์ `.vercel.app` ทันที!

---

## โครงสร้างโปรเจกต์

- `public/index.html` — หน้าเว็บหุ่นยนต์ **Bosi** (จอ OLED แสดงอารมณ์, โหมดมืด/สว่าง, แชท/เสียงไทย, เบราว์เซอร์ AI, แผงคุมบ้าน, ความจำ, ปฏิทิน & ตั๋ว)
- `api/index.py` & `vercel.json` — ตัวรัน FastAPI บน Vercel Python Serverless
- `backend/server.py` — FastAPI Server เชื่อมต่อทุกโมดูล
- `backend/llm.py` — สมอง AI ภาษาไทย (รองรับ **Gemini API ฟรี**, **Ollama ออฟไลน์ฟรี**, และโหมดออฟไลน์ในตัว)
- `backend/browser_agent.py` — Browser Agent + ระบบหยุดรออนุมัติก่อนจ่าย + ออกไฟล์ปฏิทิน `.ics`
- `backend/lifestyle.py` — แนะนำอาหารพร้อมราคาร้าน, แนะนำ/หา/เปิดหนังตามมูดอารมณ์, หาของและเทียบราคา Shopee/Lazada/ร้านทางการ, และเปิดเพลงบน YouTube / YouTube Music / Spotify / Apple Music
- `backend/location.py` — อ่านตำแหน่งปัจจุบัน (GPS → เขต/จังหวัดภาษาไทย), สภาพอากาศสด (Open-Meteo), เลือกสนามบินต้นทางใกล้สุดอัตโนมัติ และค้นหาสถานที่ใกล้ฉัน
- `backend/memory.py` — ฐานข้อมูลความจำส่วนตัวและการจองด้วย SQLite
- `backend/smarthome.py` — เชื่อม **Home Assistant REST API** คุมไฟ แอร์ ปั๊มรดน้ำ กลอนประตู และกริ่งประตู
- `backend/voice.py` — เสียงพูดภาษาไทยธรรมชาติฟรีด้วย **Edge-TTS** (`th-TH-NiwatNeural`)
- `hardware/esp32_bosi_face.ino` — โค้ด DIY หุ่นยนต์ตั้งโต๊ะจริงสำหรับ **ESP32 + จอ OLED + วงแหวนไฟ NeoPixel + เซอร์โวหันหัว**

---

## วิธีรันบนคอมพิวเตอร์หรือ Raspberry Pi (โหมดเต็มรูปแบบ + Playwright)

```bash
pip install -r requirements-local.txt
playwright install chromium
cp .env.example .env
uvicorn backend.server:app --host 0.0.0.0 --port 8000 --reload
```
