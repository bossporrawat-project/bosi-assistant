"""Persistent SQLite storage for Bosi's memory, bookings, and smart home logs."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import settings


DEFAULT_MEMORIES = [
    ("m1", "ไม่ชอบที่นั่งตรงกลาง — ขอเลือกที่นั่งริมทางเดิน (Aisle) เสมอ", "การเดินทาง", 1),
    ("m2", "ชอบเที่ยวบินช่วงเช้า และเน้นบินตรง (Nonstop)", "การเดินทาง", 0),
    ("m3", "ถ้าไม่อยู่บ้าน ให้บอกคนส่งพัสดุฝากของไว้ที่ห้อง 4", "บ้าน", 0),
    ("m4", "ต้นไม้ริมหน้าต่างต้องรดน้ำทุก 2 วัน และเปิดไฟปลูกต้นไม้ 4 ชม.", "ต้นไม้", 0),
]


class BosiMemoryStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    tag TEXT NOT NULL DEFAULT 'ทั่วไป',
                    locked INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS bookings (
                    ref_code TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    date_label TEXT NOT NULL,
                    price INTEGER NOT NULL DEFAULT 0,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS doorbell_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_time TEXT NOT NULL,
                    courier_msg TEXT NOT NULL,
                    bosi_reply TEXT NOT NULL
                );
                """
            )
            # Seed default preferences if empty
            defaults = {
                "user_name": settings.default_user_name,
                "seat_preference": "aisle",
                "parcel_instruction": "ฝากไว้ที่ห้อง 4 ได้เลยครับ ขอบคุณครับ",
            }
            for k, v in defaults.items():
                conn.execute(
                    "INSERT OR IGNORE INTO preferences (key, value) VALUES (?, ?)",
                    (k, v),
                )
            existing = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            if existing == 0:
                now = datetime.now().isoformat(timespec="seconds")
                for mid, text, tag, locked in DEFAULT_MEMORIES:
                    conn.execute(
                        "INSERT INTO memories (id, text, tag, locked, created_at) VALUES (?, ?, ?, ?, ?)",
                        (mid, text, tag, locked, now),
                    )

    # --- Preferences ---
    def get_preferences(self) -> dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM preferences").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def set_preference(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO preferences (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            if key == "seat_preference":
                seat_text = (
                    "ชอบที่นั่งริมหน้าต่าง (Window) ไม่ชอบที่นั่งตรงกลาง"
                    if value == "window"
                    else "ไม่ชอบที่นั่งตรงกลาง — ขอเลือกที่นั่งริมทางเดิน (Aisle) เสมอ"
                )
                conn.execute("UPDATE memories SET text = ? WHERE id = 'm1'", (seat_text,))
            elif key == "parcel_instruction":
                conn.execute(
                    "UPDATE memories SET text = ? WHERE id = 'm3'",
                    (f'ถ้าไม่อยู่บ้าน ให้บอกคนส่งพัสดุว่า "{value}"',),
                )

    # --- Memories ---
    def list_memories(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, text, tag, locked, created_at FROM memories ORDER BY locked DESC, rowid ASC"
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "text": r["text"],
                    "tag": r["tag"],
                    "locked": bool(r["locked"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def add_memory(self, text: str, tag: str = "กำหนดเอง") -> dict[str, Any]:
        mid = "m_" + uuid.uuid4().hex[:8]
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO memories (id, text, tag, locked, created_at) VALUES (?, ?, ?, 0, ?)",
                (mid, text.strip(), tag, now),
            )
        return {"id": mid, "text": text.strip(), "tag": tag, "locked": False, "created_at": now}

    def delete_memory(self, memory_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ? AND locked = 0", (memory_id,))
            return cur.rowcount > 0

    # --- Bookings / Calendar ---
    def list_bookings(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT ref_code, type, title, date_label, price, details_json, created_at "
                "FROM bookings ORDER BY rowid DESC"
            ).fetchall()
            results = []
            for r in rows:
                details = json.loads(r["details_json"])
                results.append(
                    {
                        **details,
                        "refCode": r["ref_code"],
                        "type": r["type"],
                        "title": r["title"],
                        "date": r["date_label"],
                        "price": r["price"],
                        "createdAt": r["created_at"],
                    }
                )
            return results

    def save_booking(self, booking: dict[str, Any]) -> dict[str, Any]:
        ref_code = booking.get("refCode") or ("BS" + uuid.uuid4().hex[:5].upper())
        now = datetime.now().strftime("%H:%M")
        payload = {**booking, "refCode": ref_code, "createdAt": now}
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO bookings (ref_code, type, title, date_label, price, details_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    ref_code,
                    payload.get("type", "flight"),
                    payload.get("title", "การจอง"),
                    payload.get("date", "เร็วๆ นี้"),
                    int(payload.get("price", 0)),
                    json.dumps(payload, ensure_ascii=False),
                    now,
                ),
            )
        return payload

    def get_booking(self, ref_code: str) -> dict[str, Any] | None:
        for b in self.list_bookings():
            if b["refCode"] == ref_code:
                return b
        return None

    # --- Doorbell Logs ---
    def add_doorbell_log(self, courier_msg: str, bosi_reply: str) -> dict[str, str]:
        t = datetime.now().strftime("%H:%M")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO doorbell_logs (event_time, courier_msg, bosi_reply) VALUES (?, ?, ?)",
                (t, courier_msg, bosi_reply),
            )
        return {"time": t, "courier": courier_msg, "reply": bosi_reply}

    def list_doorbell_logs(self, limit: int = 20) -> list[dict[str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT event_time, courier_msg, bosi_reply FROM doorbell_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [
                {"time": r["event_time"], "courier": r["courier_msg"], "reply": r["bosi_reply"]}
                for r in rows
            ]
