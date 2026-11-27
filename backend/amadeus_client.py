"""Real Amadeus GDS Flight Offers & Live Aircraft SeatMap Display API client (supports Free Sandbox & Production)."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .config import settings


def _amadeus_base_url(env_mode: str = "test") -> str:
    return "https://api.amadeus.com" if env_mode == "production" else "https://test.api.amadeus.com"


def get_amadeus_token(
    client_id: str | None = None,
    client_secret: str | None = None,
    env_mode: str = "test",
) -> tuple[str | None, str]:
    cid = (client_id or "").strip() or settings.amadeus_client_id
    csec = (client_secret or "").strip() or settings.amadeus_client_secret
    if not cid or not csec:
        return None, "missing_credentials"

    base = _amadeus_base_url(env_mode)
    data = urllib.parse.urlencode(
        {"grant_type": "client_credentials", "client_id": cid, "client_secret": csec}
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/v1/security/oauth2/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return payload.get("access_token"), "ok"
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:180]}"
    except Exception as e:
        return None, str(e)


def fetch_real_seatmap(
    origin_iata: str,
    dest_iata: str,
    date_iso: str,
    client_id: str | None = None,
    client_secret: str | None = None,
    env_mode: str = "test",
) -> dict[str, Any]:
    """Fetch a REAL aircraft seatmap from Amadeus GDS (Flight Offers -> SeatMap Display API)."""
    token, err = get_amadeus_token(client_id, client_secret, env_mode=env_mode)
    if not token:
        return {"ok": False, "error": err}

    base = _amadeus_base_url(env_mode)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # Step 1: Fetch real flight offers for this route & date
    offer_url = (
        f"{base}/v2/shopping/flight-offers"
        f"?originLocationCode={urllib.parse.quote(origin_iata.upper())}"
        f"&destinationLocationCode={urllib.parse.quote(dest_iata.upper())}"
        f"&departureDate={urllib.parse.quote(date_iso)}"
        f"&adults=1&currencyCode=THB&max=3"
    )
    try:
        req1 = urllib.request.Request(offer_url, headers=headers, method="GET")
        with urllib.request.urlopen(req1, timeout=12) as resp1:
            offers_data = json.loads(resp1.read().decode("utf-8"))
        offers = offers_data.get("data") or []
        if not offers:
            return {"ok": False, "error": f"ไม่พบเที่ยวบินในระบบ Amadeus สำหรับ {origin_iata} → {dest_iata} วันที่ {date_iso}"}
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": f"Flight Offers HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:180]}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

    # Step 2: Request live SeatMap for the first offer
    seat_body = json.dumps({"data": [offers[0]]}).encode("utf-8")
    try:
        req2 = urllib.request.Request(f"{base}/v1/shopping/seatmaps", data=seat_body, headers=headers, method="POST")
        with urllib.request.urlopen(req2, timeout=12) as resp2:
            sm_data = json.loads(resp2.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": f"SeatMap HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:180]}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

    segments = sm_data.get("data") or []
    if not segments:
        return {"ok": False, "error": "สายการบินนี้ไม่เปิดข้อมูลผังที่นั่งผ่าน Amadeus"}

    seg = segments[0]
    carrier = seg.get("carrierCode", "")
    flight_num = seg.get("number", "")
    aircraft = (seg.get("aircraft") or {}).get("code", "")
    decks = seg.get("decks") or []
    seats_out: list[dict[str, Any]] = []
    if decks:
        for seat in decks[0].get("seats") or []:
            num = seat.get("number")
            coords = seat.get("coordinates") or {}
            pricing = (seat.get("travelerPricing") or [{}])[0]
            avail = pricing.get("seatAvailabilityStatus", "BLOCKED")
            price_obj = pricing.get("price") or {}
            seat_price = price_obj.get("total")
            seat_curr = price_obj.get("currency", "THB")
            if num:
                seats_out.append({
                    "number": num,
                    "row": coords.get("x", 0),
                    "col": coords.get("y", 0),
                    "status": avail,  # AVAILABLE | OCCUPIED | BLOCKED
                    "price": seat_price,
                    "currency": seat_curr,
                })

    # Group into rows sorted by row coordinate (limit to first 12 rows for clean display)
    rows_map: dict[int, list[dict[str, Any]]] = {}
    for s in seats_out:
        rows_map.setdefault(int(s["row"]), []).append(s)
    rows_sorted = []
    for r_idx in sorted(rows_map.keys())[:12]:
        row_seats = sorted(rows_map[r_idx], key=lambda x: int(x["col"]))
        rows_sorted.append(row_seats)

    avail_count = sum(1 for s in seats_out if s["status"] == "AVAILABLE")
    return {
        "ok": True,
        "live": True,
        "source": f"Amadeus GDS ({'Production' if env_mode == 'production' else 'Sandbox'})",
        "flightCode": f"{carrier}{flight_num}",
        "aircraft": aircraft,
        "origin": origin_iata.upper(),
        "destination": dest_iata.upper(),
        "dateIso": date_iso,
        "availableCount": avail_count,
        "totalSeats": len(seats_out),
        "rows": rows_sorted,
    }
