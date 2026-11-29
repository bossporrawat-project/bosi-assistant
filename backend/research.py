"""Real-time Knowledge, News, Currency, and Web Research Engine for Bosi Thai AI Desk Robot.

Combines free, zero-key live sources:
1. Thai & English Wikipedia REST + Search APIs (encyclopedia facts, people, places, science, history)
2. Google News Thailand RSS (`news.google.com/rss/search`, live breaking news, gold prices, events)
3. DuckDuckGo Instant Answer API (`api.duckduckgo.com`, quick definitions & related topics)
4. Open ExchangeRate API (`open.er-api.com`, live currency exchange rates to/from THB)
5. Optional Gemini AI RAG synthesis (summarizes live fetched facts into natural Thai with citations)
"""
from __future__ import annotations

import html as htmllib
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Callable

USER_AGENT = "BosiAssistant/1.0 (https://bosi-assistant.vercel.app)"

CURRENCY_ALIASES: dict[str, str] = {
    "usd": "USD",
    "ดอลลาร์": "USD",
    "ดอลล่าร์": "USD",
    "ดอล": "USD",
    "เหรียญสหรัฐ": "USD",
    "jpy": "JPY",
    "เยน": "JPY",
    "เงินเยน": "JPY",
    "eur": "EUR",
    "ยูโร": "EUR",
    "gbp": "GBP",
    "ปอนด์": "GBP",
    "cny": "CNY",
    "rmb": "CNY",
    "หยวน": "CNY",
    "krw": "KRW",
    "วอน": "KRW",
    "sgd": "SGD",
    "ดอลลาร์สิงคโปร์": "SGD",
    "hkd": "HKD",
    "ดอลลาร์ฮ่องกง": "HKD",
    "twd": "TWD",
    "ดอลลาร์ไต้หวัน": "TWD",
    "aud": "AUD",
    "ดอลลาร์ออสเตรเลีย": "AUD",
    "chf": "CHF",
    "ฟรังก์": "CHF",
    "myr": "MYR",
    "ริงกิต": "MYR",
    "vnd": "VND",
    "ดอง": "VND",
    "thb": "THB",
    "บาท": "THB",
}


def clean_research_query(raw_text: str) -> str:
    """Strip conversational Thai prefixes/suffixes to isolate the core research topic."""
    q = raw_text.strip()
    q = re.sub(
        r"^(?:ช่วย|ลอง|อยากให้|โบซี่|bosi)?\s*(?:หาข้อมูล|ค้นหาข้อมูล|ค้นข้อมูล|สืบค้น|เสิร์ช|ค้นหา|หาความรู้|อยากรู้เรื่อง|อยากรู้ว่า|อยากทราบว่า|ถามหน่อยว่า|ถามหน่อย|บอกหน่อยว่า|อธิบายเรื่อง|อธิบาย|สรุปเรื่อง|สรุปข้อมูล|เช็กข่าว|เช็คข่าว|ดูข่าว|หาข่าว|search|google)\s*(?:เกี่ยวกับ|เรื่อง|ของ|คำว่า)?\s*",
        "",
        q,
        flags=re.I,
    )
    q = re.sub(
        r"\s*(?:คืออะไร|หมายถึงอะไร|คือใคร|อยู่ที่ไหน|เป็นยังไง|สูงเท่าไหร่|สูงกี่เมตร|ลึกเท่าไหร่|กว้างเท่าไหร่|ยาวเท่าไหร่|อายุเท่าไหร่|เกิดเมื่อไหร่|มีกี่จังหวัด|มีกี่คน|หน่อยครับ|หน่อยค่ะ|ให้หน่อย|ให้ที|ด้วยครับ|ด้วยค่ะ|ครับ|ค่ะ|นะ|\?)+$",
        "",
        q,
        flags=re.I,
    )
    q = re.sub(r"\s+", " ", q).strip(" \"'?!.")
    return q or raw_text.strip()


def _fetch_wikipedia(topic: str, lang: str = "th", limit: int = 3) -> list[dict[str, Any]]:
    """Search Wikipedia (`th` or `en`) and fetch lead summary + thumbnail for the top match."""
    q = urllib.parse.quote(topic)
    search_url = (
        f"https://{lang}.wikipedia.org/w/api.php"
        f"?action=query&list=search&srsearch={q}&utf8=&format=json&srlimit={limit}"
    )
    try:
        req = urllib.request.Request(search_url, headers={"User-Agent": USER_AGENT})
        data = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
        hits = (data.get("query") or {}).get("search") or []
    except Exception:
        return []

    results: list[dict[str, Any]] = []
    for idx, h in enumerate(hits[:limit]):
        title = str(h.get("title") or "").strip()
        if not title:
            continue
        raw_snip = re.sub(r"<[^>]+>", "", str(h.get("snippet") or ""))
        snippet = htmllib.unescape(raw_snip).strip()
        page_url = f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
        thumbnail = ""
        extract = snippet

        # Fetch full summary + thumbnail for the #1 hit
        if idx == 0:
            sum_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}"
            try:
                s_req = urllib.request.Request(sum_url, headers={"User-Agent": USER_AGENT})
                s_data = json.loads(urllib.request.urlopen(s_req, timeout=5).read().decode("utf-8"))
                if s_data.get("extract"):
                    extract = str(s_data["extract"]).strip()
                if isinstance(s_data.get("thumbnail"), dict):
                    thumbnail = str(s_data["thumbnail"].get("source") or "")
                if isinstance(s_data.get("content_urls"), dict):
                    desktop = s_data["content_urls"].get("desktop") or {}
                    if desktop.get("page"):
                        page_url = str(desktop["page"])
            except Exception:
                pass

        results.append({
            "title": title,
            "summary": extract,
            "url": page_url,
            "thumbnail": thumbnail,
            "source": "Wikipedia ภาษาไทย" if lang == "th" else "Wikipedia (EN)",
            "badge": "📚 สารานุกรม",
        })
    return results


def _fetch_google_news_th(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Fetch live Thai news articles and current updates from Google News RSS Thailand."""
    q = urllib.parse.quote(query)
    rss_url = f"https://news.google.com/rss/search?q={q}&hl=th&gl=TH&ceid=TH:th"
    try:
        req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
        xml_bytes = urllib.request.urlopen(req, timeout=6).read()
        root = ET.fromstring(xml_bytes)
    except Exception:
        return []

    articles: list[dict[str, Any]] = []
    for item in root.findall(".//item")[:limit]:
        raw_title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        publisher = (source_el.text or "").strip() if source_el is not None else ""

        # Google News titles usually end with " - Publisher"
        title = raw_title
        if publisher and title.endswith(f" - {publisher}"):
            title = title[: -len(f" - {publisher}")].strip()
        elif " - " in title and not publisher:
            parts = title.rsplit(" - ", 1)
            title, publisher = parts[0].strip(), parts[1].strip()

        if not title:
            continue
        articles.append({
            "title": title,
            "publisher": publisher or "Google News TH",
            "publishedAt": pub_date[:22] if pub_date else "ล่าสุด",
            "url": link,
            "badge": "📰 ข่าว/อัปเดตสด",
        })
    return articles


def _fetch_currency_rate(raw_text: str) -> dict[str, Any] | None:
    """Detect currency exchange questions (e.g. '100 ดอลลาร์ กี่บาท', 'ค่าเงินเยนวันนี้') and compute live THB rates."""
    lower = raw_text.lower()
    if not any(
        k in lower
        for k in [
            "ค่าเงิน", "อัตราแลกเปลี่ยน", "แลกเงิน", "กี่บาท", "เป็นเงินไทย",
            "ดอลลาร์", "ดอลล่าร์", "เงินเยน", "ยูโร", "ปอนด์", "หยวน", "วอน", "ริงกิต",
            "usd", "jpy", "eur", "gbp", "cny", "krw", "sgd", "hkd", "twd",
        ]
    ):
        return None

    target_code = "USD"
    for alias, code in CURRENCY_ALIASES.items():
        if code != "THB" and alias in lower:
            target_code = code
            break

    amt_match = re.search(r"([\d,]+(?:\.\d+)?)\s*(?:ดอล|เยน|ยูโร|ปอนด์|หยวน|วอน|เหรียญ|usd|jpy|eur|gbp|cny|krw|sgd|hkd|twd|aud|myr)", lower)
    amount = float(amt_match.group(1).replace(",", "")) if amt_match else (100.0 if target_code in {"JPY", "KRW", "VND"} else 1.0)

    try:
        url = f"https://open.er-api.com/v6/latest/{target_code}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        data = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
        thb_rate = float((data.get("rates") or {}).get("THB") or 0.0)
        if thb_rate <= 0:
            return None
        converted_thb = amount * thb_rate
        return {
            "base": target_code,
            "amount": amount,
            "rateToThb": thb_rate,
            "convertedThb": round(converted_thb, 2),
            "summary": f"💱 อัตราแลกเปลี่ยนสด: **{amount:g} {target_code} ≈ ฿{converted_thb:,.2f} บาท** (1 {target_code} = {thb_rate:,.4f} THB)",
        }
    except Exception:
        return None


def search_knowledge(
    raw_query: str,
    gemini_fn: Callable[[str, str], str | None] | None = None,
) -> dict[str, Any]:
    """Perform live multi-source research (Wikipedia TH/EN + Google News TH + Live FX + Gemini RAG summary)."""
    lower_raw = raw_query.lower()
    topic = clean_research_query(raw_query)
    search_term = topic if len(topic) >= 2 else raw_query.strip()

    is_news_focused = any(k in lower_raw for k in ["ข่าว", "วันนี้", "ล่าสุด", "ราคาทอง", "หุ้น", "หวย", "แผ่นดินไหว"])

    # 1. Check live currency exchange if relevant
    fx_info = _fetch_currency_rate(raw_query)

    # 2. Fetch Thai Wikipedia first; supplement with English Wikipedia if needed (skip noisy wiki on pure FX or pure news queries)
    wiki_hits: list[dict[str, Any]] = []
    if not fx_info:
        wiki_topic = re.sub(r"(วันนี้|ล่าสุด|ตอนนี้)", "", search_term).strip() or search_term
        raw_wiki = _fetch_wikipedia(wiki_topic, lang="th", limit=3)
        if len(raw_wiki) < 2:
            en_hits = _fetch_wikipedia(wiki_topic, lang="en", limit=2)
            seen_titles = {w["title"].lower() for w in raw_wiki}
            for eh in en_hits:
                if eh["title"].lower() not in seen_titles:
                    raw_wiki.append(eh)
        # Keep only Wikipedia articles relevant to the core topic tokens
        tokens = [t.lower() for t in re.split(r"\s+", wiki_topic) if len(t) >= 2]
        for w in raw_wiki:
            hay = f"{w['title']} {w['summary']}".lower()
            if not tokens or any(tok in hay for tok in tokens):
                if is_news_focused and not any(tok in w["title"].lower() for tok in tokens):
                    continue
                wiki_hits.append(w)

    # 3. Fetch live Thai news & real-time updates from Google News RSS
    news_hits = _fetch_google_news_th(search_term, limit=5)

    # 4. Build fact context and synthesize answer (via Gemini if available, or structured live summary)
    primary_summary = ""
    thumbnail = ""
    if fx_info:
        primary_summary = fx_info["summary"]
    elif is_news_focused and news_hits:
        top_news = "\n".join(f"• {n['title']} ({n['publisher']})" for n in news_hits[:3])
        primary_summary = f"📰 **อัปเดตข่าวและข้อมูลล่าสุดเกี่ยวกับ \"{search_term}\"**:\n{top_news}"
        if wiki_hits:
            thumbnail = wiki_hits[0].get("thumbnail") or ""
    elif wiki_hits:
        top_wiki = wiki_hits[0]
        thumbnail = top_wiki.get("thumbnail") or ""
        wiki_text = top_wiki["summary"]
        if len(wiki_text) > 420:
            wiki_text = wiki_text[:417].rstrip() + "..."
        primary_summary = f"📚 **{top_wiki['title']}**: {wiki_text}"
    elif news_hits:
        top_news = "\n".join(f"• {n['title']} ({n['publisher']})" for n in news_hits[:3])
        primary_summary = f"📰 **อัปเดตข่าวและข้อมูลล่าสุดเกี่ยวกับ \"{search_term}\"**:\n{top_news}"

    ai_answer = None
    if gemini_fn and (wiki_hits or news_hits or fx_info):
        context_lines: list[str] = []
        if fx_info:
            context_lines.append(fx_info["summary"])
        for w in wiki_hits[:2]:
            context_lines.append(f"[Wikipedia: {w['title']}] {w['summary']}")
        for n in news_hits[:4]:
            context_lines.append(f"[ข่าวล่าสุด: {n['publisher']}] {n['title']}")
        rag_prompt = (
            f"คำถามของผู้ใช้: {raw_query}\n\n"
            f"ข้อมูลสดที่ค้นพบจากอินเทอร์เน็ตตอนนี้:\n" + "\n".join(context_lines) + "\n\n"
            f"กรุณาสรุปคำตอบให้ถูกต้อง ชัดเจน กระชับ 2-4 ประโยค เป็นภาษาไทยที่เป็นธรรมชาติ พร้อมอ้างอิงตัวเลขหรือข้อเท็จจริงจากข้อมูลข้างต้น"
        )
        ai_answer = gemini_fn(
            rag_prompt,
            "คุณคือ Bosi ผู้ช่วย AI ค้นหาข้อมูลจริง ตอบกระชับ ชัดเจน อิงตามข้อมูลสดที่ได้รับ",
        )

    final_summary = ai_answer or primary_summary or f"ค้นหาข้อมูลเกี่ยวกับ **{search_term}** พร้อมลิงก์แหล่งข้อมูลจริงให้แล้วครับ"

    q_enc = urllib.parse.quote(search_term)
    quick_links = {
        "google": f"https://www.google.com/search?q={q_enc}&hl=th",
        "wikipedia": f"https://th.wikipedia.org/w/index.php?search={q_enc}",
        "googleNews": f"https://news.google.com/search?q={q_enc}&hl=th&gl=TH&ceid=TH:th",
        "youtube": f"https://www.youtube.com/results?search_query={q_enc}",
        "pantip": f"https://www.google.com/search?q={urllib.parse.quote(search_term + ' site:pantip.com')}&hl=th",
    }

    return {
        "kind": "research",
        "query": search_term,
        "rawQuery": raw_query,
        "title": f"🔎 ผลการค้นหาข้อมูล: {search_term}",
        "subtitle": "ดึงข้อมูลสดจาก Wikipedia + Google News Thailand + อัตราแลกเปลี่ยนสด",
        "summary": final_summary,
        "isAiSummarized": bool(ai_answer),
        "thumbnail": thumbnail,
        "fx": fx_info,
        "wiki": wiki_hits,
        "news": news_hits,
        "quickLinks": quick_links,
        "isLiveData": bool(wiki_hits or news_hits or fx_info),
    }
