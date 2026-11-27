"""Real Duffel Flights & Live Aircraft Seat Maps API v2 client (Free Sandbox & Production)."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .config import settings

DUFFEL_BASE_URL = "https://api.duffel.com"


def _duffel_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Duffel-Version": "v2",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "BosiAssistant/1.0",
    }


def test_duffel_token(api_token: str | None = None) -> dict[str, Any]:
    """Verify a Duffel Access Token (duffel_test_... or duffel_live_...)."""
    tok = (api_token or "").strip() or settings.duffel_api_token
    if not tok:
        return {"ok": False, "error": "missing_credentials"}

    mode = "Live" if tok.startswith("duffel_live_") else "Test Sandbox"
    req = urllib.request.Request(
        f"{DUFFEL_BASE_URL}/air/airports?limit=1",
        headers=_duffel_headers(tok),
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status == 200:
                return {"ok": True, "mode": mode, "status": f"Duffel API v2 ({mode})"}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:180]
        return {"ok": False, "error": f"HTTP {e.code}: {detail}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "Unexpected Duffel response"}


def parse_duffel_seatmap_response(
    sm_data: dict[str, Any],
    *,
    origin_iata: str,
    dest_iata: str,
    date_iso: str,
    airline_name: str = "",
    flight_code: str = "",
    aircraft: str = "",
    mode: str = "Test Sandbox",
) -> dict[str, Any]:
    """Convert Duffel /air/seat_maps v2 JSON into a clean cabin row grid for the Bosi UI."""
    seat_maps = sm_data.get("data") or []
    if not seat_maps:
        return {"ok": False, "error": "สายการบินนี้ยังไม่เปิดข้อมูลผังที่นั่งผ่าน Duffel"}

    first_map = seat_maps[0]
    cabins = first_map.get("cabins") or []
    if not cabins:
        return {"ok": False, "error": "ไม่พบข้อมูลห้องโดยสาร (Cabin) ในผังที่นั่ง"}

    # Prefer economy cabin if multiple cabins exist
    cabin = next((c for c in cabins if c.get("cabin_class") == "economy"), cabins[0])
    cabin_class = cabin.get("cabin_class", "economy")
    raw_rows = cabin.get("rows") or []

    parsed_rows: list[list[dict[str, Any]]] = []
    total_seats = 0
    available_count = 0

    for row in raw_rows:
        sections = row.get("sections") or []
        row_cells: list[dict[str, Any]] = []
        has_any_element = False

        for sec_idx, sec in enumerate(sections):
            if sec_idx > 0:
                row_cells.append({"type": "aisle"})
            for el in sec.get("elements") or []:
                el_type = el.get("type", "empty")
                if el_type == "seat":
                    has_any_element = True
                    total_seats += 1
                    designator = str(el.get("designator") or "").strip()
                    services = el.get("available_services") or []
                    is_avail = len(services) > 0
                    if is_avail:
                        available_count += 1
                    svc = services[0] if is_avail else {}
                    row_cells.append({
                        "type": "seat",
                        "number": designator,
                        "status": "AVAILABLE" if is_avail else "OCCUPIED",
                        "price": svc.get("total_amount"),
                        "currency": svc.get("total_currency", ""),
                        "disclosures": el.get("disclosures") or [],
                    })
                elif el_type in {"exit_row", "lavatory", "galley", "bassinet", "empty"}:
                    has_any_element = True
                    row_cells.append({"type": el_type})

        if has_any_element and any(c.get("type") != "aisle" for c in row_cells):
            parsed_rows.append(row_cells)

    # Cap to first 14 rows for clean UI readability
    display_rows = parsed_rows[:14]

    return {
        "ok": True,
        "provider": "duffel",
        "source": f"Duffel API v2 ({mode})",
        "airline": airline_name,
        "flightCode": flight_code or f"{origin_iata}→{dest_iata}",
        "aircraft": aircraft,
        "cabinClass": cabin_class,
        "origin": origin_iata.upper(),
        "destination": dest_iata.upper(),
        "dateIso": date_iso,
        "totalSeats": total_seats,
        "availableCount": available_count,
        "rows": display_rows,
    }


def fetch_duffel_seatmap(
    origin_iata: str,
    dest_iata: str,
    date_iso: str,
    api_token: str | None = None,
) -> dict[str, Any]:
    """Fetch a REAL aircraft seat map from Duffel API v2 (Offer Request -> Seat Maps)."""
    tok = (api_token or "").strip() or settings.duffel_api_token
    if not tok:
        return {"ok": False, "error": "missing_credentials"}

    mode = "Live" if tok.startswith("duffel_live_") else "Test Sandbox"
    headers = _duffel_headers(tok)

    # Step 1: Create Offer Request and return offers immediately
    offer_payload = {
        "data": {
            "slices": [
                {
                    "origin": origin_iata.upper(),
                    "destination": dest_iata.upper(),
                    "departure_date": date_iso,
                }
            ],
            "passengers": [{"type": "adult"}],
            "cabin_class": "economy",
            "max_connections": 1,
        }
    }
    try:
        req1 = urllib.request.Request(
            f"{DUFFEL_BASE_URL}/air/offer_requests?return_offers=true&supplier_timeout=9000",
            data=json.dumps(offer_payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req1, timeout=14) as resp1:
            offer_resp = json.loads(resp1.read().decode("utf-8"))
        offers = (offer_resp.get("data") or {}).get("offers") or []
        if not offers:
            return {
                "ok": False,
                "error": f"ไม่พบเที่ยวบินในระบบ Duffel สำหรับ {origin_iata.upper()} → {dest_iata.upper()} วันที่ {date_iso}",
            }
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:220]
        return {"ok": False, "error": f"Duffel Offer Request HTTP {e.code}: {detail}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

    # Step 2: Try up to 4 offers to find one whose airline exposes live seat maps
    last_err = "สายการบินในเส้นทางนี้ยังไม่เปิดผังที่นั่งผ่าน Duffel"
    for offer in offers[:4]:
        offer_id = offer.get("id")
        if not offer_id:
            continue
        owner_name = (offer.get("owner") or {}).get("name", "")
        slices = offer.get("slices") or []
        seg = ((slices[0].get("segments") or [{}])[0]) if slices else {}
        carrier = (seg.get("marketing_carrier") or {}).get("iata_code", "")
        flight_num = seg.get("marketing_carrier_flight_number", "")
        aircraft = (seg.get("aircraft") or {}).get("name") or (seg.get("aircraft") or {}).get("iata_code", "")
        flight_code = f"{carrier}{flight_num}".strip() or owner_name

        try:
            sm_url = f"{DUFFEL_BASE_URL}/air/seat_maps?offer_id={urllib.parse.quote(offer_id)}"
            req2 = urllib.request.Request(sm_url, headers=headers, method="GET")
            with urllib.request.urlopen(req2, timeout=12) as resp2:
                sm_data = json.loads(resp2.read().decode("utf-8"))
            parsed = parse_duffel_seatmap_response(
                sm_data,
                origin_iata=origin_iata,
                dest_iata=dest_iata,
                date_iso=date_iso,
                airline_name=owner_name,
                flight_code=flight_code,
                aircraft=aircraft,
                mode=mode,
            )
            if parsed.get("ok"):
                return parsed
            last_err = parsed.get("error", last_err)
        except urllib.error.HTTPError as e:
            last_err = f"Duffel SeatMap HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:180]}"
        except Exception as e:
            last_err = str(e)

    return {"ok": False, "error": last_err}
