"""Automated tests for Bosi Thai AI Desk Robot Backend."""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from backend.browser_agent import BosiBrowserAgent
from backend.llm import BosiBrain
from backend.memory import BosiMemoryStore
from backend.smarthome import SmartHomeController


class TestBosiBackend(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_bosi.db"
        self.store = BosiMemoryStore(self.db_path)
        self.agent = BosiBrowserAgent(self.store)
        self.smarthome = SmartHomeController(self.store)
        self.brain = BosiBrain(self.store, self.agent, self.smarthome)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_memory_and_seat_preference_respected(self) -> None:
        # Default seat preference is aisle -> 14C
        res1 = asyncio.run(self.brain.process_message("จองตั๋วเครื่องบินไปแวนคูเวอร์ เช้าวันศุกร์"))
        self.assertEqual(res1["action"], "booking_draft")
        self.assertEqual(res1["draft"]["seat"], "14C")
        self.assertEqual(res1["draft"]["destCode"], "YVR")
        self.assertTrue(res1["draft"]["requiresApproval"])

        # Confirm booking
        res2 = asyncio.run(self.brain.process_message("จองเลย"))
        self.assertEqual(res2["action"], "booking_confirmed")
        ref = res2["booking"]["refCode"]
        ics = self.agent.generate_ics(ref)
        self.assertIsNotNone(ics)
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("Bosi Thai Assistant", ics)

        # Teach Bosi window seat preference
        mem_res = asyncio.run(self.brain.process_message("จำไว้ว่าฉันชอบริมหน้าต่าง"))
        self.assertEqual(mem_res["action"], "memory_updated")

        # Next flight should select window seat 14A
        res3 = asyncio.run(self.brain.process_message("จองตั๋วไปโตเกียว"))
        self.assertEqual(res3["draft"]["seat"], "14A")
        self.assertEqual(res3["draft"]["destCode"], "NRT")

    def test_hotel_and_restaurant_booking(self) -> None:
        h = asyncio.run(self.brain.process_message("จองโรงแรมเชียงใหม่ 3 คืน"))
        self.assertEqual(h["action"], "booking_draft")
        self.assertEqual(h["draft"]["nights"], 3)

        c = asyncio.run(self.brain.process_message("ยกเลิก"))
        self.assertEqual(c["action"], "booking_cancelled")
        self.assertIsNone(self.agent.pending_booking)

        r = asyncio.run(self.brain.process_message("จองร้านอาหารญี่ปุ่น 4 ที่"))
        self.assertEqual(r["draft"]["guests"], 4)

    def test_away_mode_doorbell_and_welcome_home(self) -> None:
        away = asyncio.run(self.brain.process_message("จะไม่อยู่บ้าน 7 วัน เปิดโหมดเฝ้าบ้าน"))
        self.assertEqual(away["action"], "away_mode")
        self.assertTrue(away["smarthome"]["awayMode"])
        self.assertEqual(away["smarthome"]["awayDays"], 7)

        bell = asyncio.run(self.brain.process_message("มีคนส่งพัสดุกดกริ่ง"))
        self.assertEqual(bell["action"], "doorbell")
        self.assertGreaterEqual(len(bell["smarthome"]["doorbellLogs"]), 1)

        home = asyncio.run(self.brain.process_message("กลับมาแล้ว คิดถึงมั้ย"))
        self.assertEqual(home["action"], "welcome_home")
        self.assertEqual(home["emotion"], "love")
        self.assertFalse(home["smarthome"]["awayMode"])

    def test_lifestyle_food_movies_shopping_and_music(self) -> None:
        food = asyncio.run(self.brain.process_message("แนะนำอาหารญี่ปุ่นราคาไม่แพง"))
        self.assertEqual(food["action"], "lifestyle")
        self.assertEqual(food["lifestyle"]["kind"], "food")
        self.assertGreaterEqual(len(food["lifestyle"]["items"]), 2)
        self.assertIn("priceRange", food["lifestyle"]["items"][0])

        movie = asyncio.run(self.brain.process_message("แนะนำหนังตามมูดเศร้าฮีลใจ"))
        self.assertEqual(movie["action"], "lifestyle")
        self.assertEqual(movie["lifestyle"]["kind"], "movie")
        self.assertIn("netflix", movie["lifestyle"]["items"][0]["links"])

        shop = asyncio.run(self.brain.process_message("หาซื้อหูฟังไร้สายเทียบราคาให้หน่อย"))
        self.assertEqual(shop["action"], "lifestyle")
        self.assertEqual(shop["lifestyle"]["kind"], "shopping")
        offers = shop["lifestyle"]["offers"]
        self.assertTrue(offers[0]["price"] <= offers[-1]["price"])
        self.assertTrue(offers[0]["isBest"])

        music = asyncio.run(self.brain.process_message("เปิดเพลง Three Man Down ฝนตกไหม"))
        self.assertEqual(music["action"], "lifestyle")
        self.assertEqual(music["lifestyle"]["kind"], "music")
        self.assertIn("spotify", music["lifestyle"]["appLinks"])
        self.assertIn("youtube", music["lifestyle"]["appLinks"])

    def test_custom_names_and_real_booking_links(self) -> None:
        # Custom user name
        nm = asyncio.run(self.brain.process_message("ฉันชื่อบอส"))
        self.assertEqual(nm["action"], "name_updated")
        self.assertEqual(nm["userName"], "บอส")

        # Real origin -> destination flight route + live links
        fl = asyncio.run(self.brain.process_message("จองตั๋วจากเชียงใหม่ไปโอซาก้า พรุ่งนี้"))
        self.assertEqual(fl["draft"]["originCode"], "CNX")
        self.assertEqual(fl["draft"]["destCode"], "KIX")
        self.assertIn("google.com/travel/flights", fl["draft"]["liveLinks"]["googleFlights"])
        self.assertIn("skyscanner.co.th", fl["draft"]["liveLinks"]["skyscanner"])

        # Arbitrary hotel city outside original list
        ht = asyncio.run(self.brain.process_message("จองโรงแรมขอนแก่น 2 คืน"))
        self.assertEqual(ht["draft"]["city"], "ขอนแก่น")
        self.assertIn("agoda.com", ht["draft"]["liveLinks"]["agoda"])
        self.assertIn("booking.com", ht["draft"]["liveLinks"]["booking"])

        # Arbitrary restaurant name
        rt = asyncio.run(self.brain.process_message("จองโต๊ะร้านสุกี้ตี๋น้อย 4 ที่"))
        self.assertEqual(rt["draft"]["restaurant"], "สุกี้ตี๋น้อย")
        self.assertEqual(rt["draft"]["guests"], 4)
        self.assertIn("hungryhub.com", rt["draft"]["liveLinks"]["hungryhub"])

        # Custom food query
        fd = asyncio.run(self.brain.process_message("แนะนำร้านก๋วยเตี๋ยวเรือแถวอนุสาวรีย์"))
        self.assertEqual(fd["lifestyle"]["kind"], "food")
        self.assertIn("ก๋วยเตี๋ยวเรือ", fd["lifestyle"]["title"])

    def test_location_and_nearest_airport_integration(self) -> None:
        from backend.location import find_nearest_airport

        # Chiang Mai coordinates -> CNX nearest airport
        ap = find_nearest_airport(18.7883, 98.9853)
        self.assertEqual(ap["code"], "CNX")

        # Asking where am I without GPS triggers request_location
        ask = asyncio.run(self.brain.process_message("ตอนนี้ฉันอยู่ที่ไหน"))
        self.assertEqual(ask["action"], "request_location")

        # Flight booking with Chiang Mai GPS automatically uses CNX as origin!
        cnx_loc = {"lat": 18.7883, "lon": 98.9853, "label": "เมืองเชียงใหม่, เชียงใหม่", "nearestAirport": ap}
        fl = asyncio.run(self.brain.process_message("จองตั๋วไปโตเกียว", location=cnx_loc))
        self.assertEqual(fl["draft"]["originCode"], "CNX")
        self.assertEqual(fl["draft"]["destCode"], "NRT")

    def test_flexible_dates_and_followup_date_switch(self) -> None:
        # Thai month name
        dt1, lbl1 = self.agent.parse_travel_date("จองตั๋วไปโตเกียว 20 ธันวา")
        self.assertEqual((dt1.month, dt1.day), (12, 20))
        self.assertIn("20 ธ.ค.", lbl1)

        # Thai abbreviated month + next year rollover
        dt2, _ = self.agent.parse_travel_date("จองตั๋วไปเชียงใหม่ 15 ม.ค.")
        self.assertEqual((dt2.month, dt2.day), (1, 15))
        self.assertEqual(dt2.year, 2027)

        # Numeric DD/MM
        dt3, _ = self.agent.parse_travel_date("จองตั๋วไปภูเก็ต 25/12")
        self.assertEqual((dt3.month, dt3.day), (12, 25))

        # Custom non-preset city with trailing date stripped cleanly
        _, dest_custom = self.agent.parse_route("จองตั๋วไปมิลาน 20 ธันวา")
        self.assertEqual(dest_custom["city"], "มิลาน")

        # Follow-up date change keeps same route and updates dateIso
        first = asyncio.run(self.brain.process_message("จองตั๋วไปโตเกียว 20 ธันวา"))
        self.assertEqual(first["draft"]["dateIso"], "2026-12-20")
        switched = asyncio.run(self.brain.process_message("เปลี่ยนเป็นวันที่ 25 ธันวา"))
        self.assertEqual(switched["action"], "booking_draft")
        self.assertEqual(switched["draft"]["destCode"], "NRT")
        self.assertEqual(switched["draft"]["dateIso"], "2026-12-25")

    def test_favorite_song_and_artist_memory_playback(self) -> None:
        # Save favorite song
        m_song = asyncio.run(self.brain.process_message("จำไว้ว่าฉันชอบเพลง โต๊ะริม"))
        self.assertEqual(m_song["action"], "memory_updated")
        self.assertTrue(any(m["tag"] == "เพลงที่ชอบ" and "โต๊ะริม" in m["text"] for m in m_song["memories"]))

        # Save favorite artist
        m_art = asyncio.run(self.brain.process_message("ฉันชอบนักร้อง Jeff Satur"))
        self.assertEqual(m_art["action"], "memory_updated")
        self.assertTrue(any(m["tag"] == "นักร้องที่ชอบ" and "Jeff Satur" in m["text"] for m in m_art["memories"]))

        # Play favorite song from memory
        p_song = asyncio.run(self.brain.process_message("เปิดเพลงที่ชอบ"))
        self.assertEqual(p_song["action"], "lifestyle")
        self.assertEqual(p_song["lifestyle"]["kind"], "music")
        self.assertIn("โต๊ะริม", p_song["lifestyle"]["query"])

        # Find & play songs from favorite artist in memory
        p_art = asyncio.run(self.brain.process_message("หาเพลงนักร้องที่ชอบ"))
        self.assertEqual(p_art["action"], "lifestyle")
        self.assertEqual(p_art["lifestyle"]["kind"], "music")
        self.assertIn("Jeff Satur", p_art["lifestyle"]["query"])
        self.assertTrue(bool(p_art["lifestyle"]["youtubeId"]))

    def test_real_hotels_nearby_restaurants_seatmap_and_ha(self) -> None:
        from backend.duffel_client import fetch_duffel_seatmap, parse_duffel_seatmap_response

        # Live Google Hotels fetch sorted ascending by pricePerNight
        ht = asyncio.run(self.brain.process_message("จองโรงแรมเชียงใหม่ 2 คืน"))
        self.assertEqual(ht["action"], "booking_draft")
        self.assertEqual(ht["draft"]["type"], "hotel")
        hotels = ht["draft"]["hotels"]
        self.assertGreaterEqual(len(hotels), 2)
        prices = [h["pricePerNight"] for h in hotels]
        self.assertEqual(prices, sorted(prices))

        # Real nearby restaurants around Bangkok Siam GPS (Nominatim)
        bkk_loc = {"lat": 13.7466, "lon": 100.5347, "label": "ปทุมวัน, กรุงเทพมหานคร"}
        food = asyncio.run(self.brain.process_message("แนะนำร้านอร่อยใกล้ฉัน", location=bkk_loc))
        self.assertEqual(food["action"], "lifestyle")
        self.assertEqual(food["lifestyle"]["kind"], "food")
        self.assertGreaterEqual(len(food["lifestyle"]["items"]), 1)

        # Duffel SeatMap gracefully handles missing credentials
        sm = fetch_duffel_seatmap("BKK", "NRT", "2026-12-20", api_token="")
        self.assertFalse(sm["ok"])
        self.assertEqual(sm["error"], "missing_credentials")

        # Duffel v2 seat map parser handles sections/aisles, exit_row, free & paid seats, occupied seats
        sample_duffel = {
            "data": [{
                "cabins": [{
                    "cabin_class": "economy",
                    "rows": [
                        {
                            "sections": [
                                {"elements": [
                                    {"type": "seat", "designator": "14A", "available_services": [{"total_amount": "0.0", "total_currency": "THB"}]},
                                    {"type": "seat", "designator": "14B", "available_services": []},
                                    {"type": "seat", "designator": "14C", "available_services": [{"total_amount": "450.0", "total_currency": "THB"}]},
                                ]},
                                {"elements": [
                                    {"type": "seat", "designator": "14D", "available_services": [{"total_amount": "450.0", "total_currency": "THB"}]},
                                ]},
                            ]
                        },
                        {"sections": [{"elements": [{"type": "exit_row"}]}]},
                    ],
                }]
            }]
        }
        parsed = parse_duffel_seatmap_response(
            sample_duffel, origin_iata="BKK", dest_iata="NRT", date_iso="2026-12-20", flight_code="TG640"
        )
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["totalSeats"], 4)
        self.assertEqual(parsed["availableCount"], 3)
        self.assertTrue(any(cell.get("type") == "aisle" for cell in parsed["rows"][0]))
        self.assertEqual(parsed["rows"][1][0]["type"], "exit_row")

        # Home Assistant gracefully handles missing credentials
        ha = self.smarthome.fetch_live_ha_devices("", "")
        self.assertFalse(ha["ok"])

    def test_live_knowledge_news_and_currency_research(self) -> None:
        # 1. Encyclopedia knowledge lookup (Wikipedia TH + Google News TH)
        res1 = asyncio.run(self.brain.process_message("หาข้อมูล ดอยอินทนนท์ สูงเท่าไหร่"))
        self.assertEqual(res1["action"], "lifestyle")
        self.assertEqual(res1["lifestyle"]["kind"], "research")
        self.assertTrue(res1["lifestyle"]["isLiveData"])
        self.assertGreaterEqual(len(res1["lifestyle"]["wiki"]), 1)
        self.assertIn("ดอยอินทนนท์", res1["lifestyle"]["summary"])

        # 2. Live news lookup (Google News Thailand RSS)
        res2 = asyncio.run(self.brain.process_message("เช็กข่าวราคาทองวันนี้"))
        self.assertEqual(res2["action"], "lifestyle")
        self.assertEqual(res2["lifestyle"]["kind"], "research")
        self.assertGreaterEqual(len(res2["lifestyle"]["news"]), 1)

        # 3. Live currency conversion to THB
        res3 = asyncio.run(self.brain.process_message("100 ดอลลาร์ เท่ากับกี่บาท"))
        self.assertEqual(res3["action"], "lifestyle")
        self.assertEqual(res3["lifestyle"]["kind"], "research")
        self.assertIsNotNone(res3["lifestyle"]["fx"])
        self.assertEqual(res3["lifestyle"]["fx"]["base"], "USD")
        self.assertGreater(res3["lifestyle"]["fx"]["convertedThb"], 1000)

    def test_ollama_primary_chat_and_probe(self) -> None:
        import json
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class MockOllamaHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                if self.path == "/api/tags":
                    body = json.dumps({"models": [{"name": "gemma3:4b"}, {"name": "qwen2.5:7b"}]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                body = json.dumps({"message": {"role": "assistant", "content": "สวัสดีครับ ตอบจาก Ollama ฟรีบนเครื่องเลยครับ!"}}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

        srv = HTTPServer(("127.0.0.1", 0), MockOllamaHandler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            url = f"http://127.0.0.1:{port}"
            probe = self.brain.probe_ollama(ollama_url_override=url, ollama_model_override="gemma3:4b")
            self.assertTrue(probe["ok"])
            self.assertIn("gemma3:4b", probe["models"])

            chat_res = asyncio.run(
                self.brain.process_message(
                    "วันนี้เล่าเรื่องอวกาศให้ฟังหน่อย",
                    ollama_url=url,
                    ollama_model="gemma3:4b",
                    ai_provider="ollama",
                )
            )
            self.assertEqual(chat_res["action"], "chat")
            self.assertEqual(chat_res["aiEngine"], "ollama")
            self.assertIn("Ollama", chat_res["reply"])
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
