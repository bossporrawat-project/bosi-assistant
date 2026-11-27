"""Smart Home & Away Mode controller with real Home Assistant REST API support."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .config import settings
from .memory import BosiMemoryStore


class SmartHomeController:
    """Controls real Home Assistant entities when configured, or local simulated devices."""

    # Map Bosi logical device IDs to optional Home Assistant entity IDs
    HA_ENTITY_MAP = {
        "hallLight": ("light", "light.hallway"),
        "livingLamp": ("light", "light.living_room_lamp"),
        "ac": ("climate", "climate.living_room"),
        "plant": ("switch", "switch.plant_water_pump"),
        "lock": ("lock", "lock.front_door"),
        "camera": ("switch", "switch.door_camera_motion"),
    }

    def __init__(self, store: BosiMemoryStore) -> None:
        self.store = store
        self.away_mode = False
        self.away_days = 0
        self.devices: list[dict[str, Any]] = [
            {"id": "hallLight", "name": "ไฟห้องโถง", "icon": "💡", "on": True, "detail": "เปิดอยู่"},
            {"id": "livingLamp", "name": "โคมไฟห้องนั่งเล่น", "icon": "🛋️", "on": False, "detail": "รอเปิดอัตโนมัติตอนเย็น"},
            {"id": "ac", "name": "แอร์ / ระบบทำความเย็น", "icon": "❄️", "on": True, "detail": "ปกติ 24°C"},
            {"id": "plant", "name": "ปั๊มรดน้ำ & ไฟปลูกต้นไม้", "icon": "🪴", "on": False, "detail": "ความชื้นดิน 68%"},
            {"id": "lock", "name": "กลอนประตูอัจฉริยะ", "icon": "🔒", "on": True, "detail": "ล็อกเรียบร้อย"},
            {"id": "camera", "name": "กล้องหน้าประตู", "icon": "📷", "on": True, "detail": "ตรวจจับปกติ"},
        ]

    @property
    def home_assistant_connected(self) -> bool:
        return bool(settings.ha_url and settings.ha_token)

    def _call_home_assistant(self, domain: str, service: str, entity_id: str) -> bool:
        if not self.home_assistant_connected:
            return False
        url = f"{settings.ha_url.rstrip('/')}/api/services/{domain}/{service}"
        payload = json.dumps({"entity_id": entity_id}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {settings.ha_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return 200 <= resp.status < 300
        except urllib.error.URLError:
            return False

    def get_state(self) -> dict[str, Any]:
        return {
            "awayMode": self.away_mode,
            "awayDays": self.away_days,
            "homeAssistantConnected": self.home_assistant_connected,
            "devices": self.devices,
            "doorbellLogs": self.store.list_doorbell_logs(),
        }

    def toggle_device(self, device_id: str, force_on: bool | None = None) -> dict[str, Any] | None:
        dev = next((d for d in self.devices if d["id"] == device_id), None)
        if not dev:
            return None
        dev["on"] = (not dev["on"]) if force_on is None else force_on
        details = {
            "hallLight": ("เปิดอยู่", "ปิดแล้ว"),
            "livingLamp": ("เปิดอยู่ (สว่างอุ่น)", "ปิดอยู่"),
            "ac": ("โหมด Eco 27°C" if self.away_mode else "ปกติ 24°C", "ปิดเครื่อง"),
            "plant": ("กำลังรดน้ำ + ไฟปลูกต้นไม้", "รดน้ำเรียบร้อย (ความชื้น 82%)"),
            "lock": ("ล็อกเรียบร้อย", "ปลดล็อก (ระวังความปลอดภัย)"),
            "camera": ("บันทึกภาพปกติ", "ปิดกล้องชั่วคราว"),
        }
        on_txt, off_txt = details.get(device_id, ("เปิด", "ปิด"))
        dev["detail"] = on_txt if dev["on"] else off_txt

        # Sync to real Home Assistant if configured
        if device_id in self.HA_ENTITY_MAP:
            domain, entity_id = self.HA_ENTITY_MAP[device_id]
            if domain == "lock":
                svc = "lock" if dev["on"] else "unlock"
            else:
                svc = "turn_on" if dev["on"] else "turn_off"
            self._call_home_assistant(domain, svc, entity_id)
        return dev

    def activate_away_mode(self, days: int = 7) -> dict[str, Any]:
        self.away_mode = True
        self.away_days = max(1, days)
        self.toggle_device("hallLight", False)
        self.toggle_device("livingLamp", True)
        self.toggle_device("ac", True)
        self.toggle_device("plant", True)
        self.toggle_device("lock", True)
        for d in self.devices:
            if d["id"] == "hallLight":
                d["detail"] = "ปิดไฟที่ลืมเปิดไว้แล้ว"
            elif d["id"] == "livingLamp":
                d["detail"] = "ตั้งเปิดอัตโนมัติทุกเย็น 18:30"
            elif d["id"] == "ac":
                d["detail"] = "โหมด Eco ประหยัดไฟ 27°C"
            elif d["id"] == "plant":
                d["detail"] = "ตั้งรดน้ำอัตโนมัติทุก 2 วัน"
            elif d["id"] == "lock":
                d["detail"] = "ล็อกแน่นหนา • เช็กทุก 22:00 น."
        return self.get_state()

    def welcome_home(self) -> dict[str, Any]:
        days_gone = self.away_days if self.away_mode and self.away_days > 0 else 7
        self.away_mode = False
        self.away_days = 0
        self.toggle_device("hallLight", True)
        self.toggle_device("livingLamp", True)
        self.toggle_device("ac", True)
        self.toggle_device("plant", False)
        for d in self.devices:
            if d["id"] == "hallLight":
                d["detail"] = "เปิดต้อนรับกลับบ้าน"
            elif d["id"] == "livingLamp":
                d["detail"] = "เปิดแสงอุ่นต้อนรับ"
            elif d["id"] == "ac":
                d["detail"] = "ปรับกลับเป็น 24°C เย็นสบาย"
        return {"daysGone": days_gone, "state": self.get_state()}

    def handle_doorbell(self, courier_msg: str = "สวัสดีครับ มีพัสดุมาส่งห้อง 3B ครับ") -> dict[str, Any]:
        prefs = self.store.get_preferences()
        reply = prefs.get("parcel_instruction", "ฝากไว้ที่ห้อง 4 ได้เลยครับ ขอบคุณครับ")
        entry = self.store.add_doorbell_log(courier_msg, reply)
        return {"entry": entry, "state": self.get_state()}

    def fetch_live_ha_devices(self, ha_url: str | None = None, ha_token: str | None = None) -> dict[str, Any]:
        """Connect to a real Home Assistant instance and pull actual lights, switches, climate, and locks."""
        base = (ha_url or settings.ha_url or "").strip().rstrip("/")
        token = (ha_token or settings.ha_token or "").strip()
        if not base or not token:
            return {"ok": False, "error": "กรุณาระบุ Home Assistant URL และ Long-Lived Access Token"}
        req = urllib.request.Request(
            f"{base}/api/states",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                states = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return {"ok": False, "error": f"Home Assistant HTTP {e.code}"}
        except Exception as e:
            return {"ok": False, "error": f"เชื่อมต่อ Home Assistant ไม่ได้: {e}"}

        icon_map = {"light": "💡", "switch": "🔌", "climate": "❄️", "lock": "🔒", "fan": "🌀", "cover": "🪟"}
        live_devices = []
        for s in states:
            eid = str(s.get("entity_id") or "")
            domain = eid.split(".")[0] if "." in eid else ""
            if domain not in icon_map:
                continue
            attrs = s.get("attributes") or {}
            st_val = str(s.get("state") or "off")
            is_on = st_val in ("on", "locked", "cool", "heat", "auto", "open")
            live_devices.append({
                "id": eid,
                "domain": domain,
                "name": attrs.get("friendly_name") or eid,
                "icon": icon_map[domain],
                "on": is_on,
                "detail": f"สถานะจริง: {st_val} ({eid})",
                "live": True,
            })
            if len(live_devices) >= 16:
                break
        return {"ok": True, "count": len(live_devices), "devices": live_devices}

    def toggle_live_ha_entity(self, entity_id: str, turn_on: bool, ha_url: str | None = None, ha_token: str | None = None) -> dict[str, Any]:
        base = (ha_url or settings.ha_url or "").strip().rstrip("/")
        token = (ha_token or settings.ha_token or "").strip()
        if not base or not token:
            return {"ok": False, "error": "missing_ha_credentials"}
        domain = entity_id.split(".")[0] if "." in entity_id else "homeassistant"
        if domain == "lock":
            service = "lock" if turn_on else "unlock"
        elif domain == "cover":
            service = "open_cover" if turn_on else "close_cover"
        else:
            service = "turn_on" if turn_on else "turn_off"
        req = urllib.request.Request(
            f"{base}/api/services/{domain}/{service}",
            data=json.dumps({"entity_id": entity_id}).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                return {"ok": 200 <= resp.status < 300, "entity_id": entity_id, "service": f"{domain}.{service}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}
