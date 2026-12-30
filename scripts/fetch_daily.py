#!/usr/bin/env python3
"""
Automated Daily Current Affairs Fetcher for Bank & SSC Aspirants (Gemini API).
Fetches free Indian news/official RSS feeds, filters & summarizes exam-relevant
items via the free-tier Gemini API (GEMINI_API_KEY), and saves to data/daily/YYYY-MM-DD.json.
"""

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DAILY_DIR = DATA_DIR / "daily"
INDEX_FILE = DATA_DIR / "index.json"
CONFIG_FILE = ROOT / "config.json"

IST = ZoneInfo("Asia/Kolkata")

RSS_FEEDS = [
    ("PIB India", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
    ("RBI Press Releases", "https://www.rbi.org.in/pressreleases_rss.xml"),
    ("The Hindu National", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("The Hindu Business", "https://www.thehindu.com/business/feeder/default.rss"),
    ("LiveMint Economy", "https://www.livemint.com/rss/economy"),
    ("LiveMint Money", "https://www.livemint.com/rss/money"),
    ("The Hindu Sports", "https://www.thehindu.com/sport/feeder/default.rss"),
]

# Active free-tier Gemini models (Dec 2026) in priority order
PREFERRED_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
]


def load_config() -> dict:
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    return {
        "siteName": "GAflashcard",
        "categories": [
            "Banking & Economy",
            "RBI & Finance",
            "National",
            "Appointments",
            "Schemes & Polity",
            "Awards & Honours",
            "Sports",
            "International",
            "Science & Defence",
        ],
    }


def clean_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:450]


def fetch_rss_items(max_per_feed: int = 12) -> list[dict]:
    collected = []
    seen_titles = set()
    headers = {"User-Agent": "GAflashcard-NewsBot/1.0"}

    for source_name, url in RSS_FEEDS:
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
            for entry in feed.entries[:max_per_feed]:
                title = clean_html(entry.get("title", ""))
                if not title:
                    continue
                norm = title.lower()
                if norm in seen_titles:
                    continue
                seen_titles.add(norm)
                collected.append({
                    "source": source_name,
                    "title": title,
                    "summary": clean_html(entry.get("summary", entry.get("description", ""))),
                    "url": entry.get("link", ""),
                })
        except Exception as exc:
            print(f"[WARN] Skipped feed {source_name}: {exc}", file=sys.stderr)

    return collected


def parse_json_safely(raw_text: str):
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def normalize_items(raw_items: list, valid_categories: list[str]) -> list[dict]:
    valid_set = set(valid_categories)
    normalized = []
    for idx, item in enumerate(raw_items, 1):
        if not isinstance(item, dict):
            continue
        headline = str(item.get("headline") or "").strip()
        if not headline:
            continue
        cat = str(item.get("category") or "National").strip()
        if cat not in valid_set:
            cat = valid_categories[0] if valid_categories else "National"
        exam_tag = str(item.get("exam_tag") or "Both").strip()
        if exam_tag not in {"Bank", "SSC", "Both"}:
            exam_tag = "Both"
        bullets = item.get("bullets") or []
        if isinstance(bullets, str):
            bullets = [bullets]
        bullets = [str(b).strip() for b in bullets if str(b).strip()][:4]
        if not bullets:
            continue
        slug = str(item.get("id") or f"item-{idx}").strip()
        normalized.append({
            "id": slug,
            "headline": headline,
            "category": cat,
            "exam_tag": exam_tag,
            "bullets": bullets,
            "static_gk": str(item.get("static_gk") or "").strip(),
            "source": str(item.get("source") or "").strip(),
            "url": str(item.get("url") or "").strip(),
        })
    return normalized


def discover_flash_models(api_key: str) -> list[str]:
    """Auto-discover available Gemini Flash models if preferred IDs ever change."""
    try:
        resp = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}",
            timeout=20,
        )
        if not resp.ok:
            return []
        models = []
        for m in resp.json().get("models", []):
            name = (m.get("name") or "").replace("models/", "")
            methods = m.get("supportedGenerationMethods", [])
            if "generateContent" in methods and "flash" in name.lower() and "image" not in name.lower() and "tts" not in name.lower() and "audio" not in name.lower():
                models.append(name)
        return models
    except Exception:
        return []


def build_prompt(raw_items: list[dict], target_date: str, categories: list[str]) -> str:
    return f"""
You are an expert Indian General Awareness editor for IBPS PO/Clerk, SBI PO/Clerk, RBI Grade B/Assistant, and SSC CGL/CHSL exams.
Today's date (IST): {target_date}

Below is a list of raw news headlines and summaries fetched from official Indian feeds and newspapers.
Select the 10 to 15 MOST exam-relevant items for Banking and SSC aspirants.
STRICT RULES:
1. Ignore political speeches, crime, entertainment gossip, local accidents, and opinion pieces.
2. Prioritize: RBI/SEBI/NABARD circulars & rates, GDP/inflation/economic reports, government schemes & cabinet approvals, major appointments/resignations, national & international summits/MoUs, awards, defence/ISRO milestones, sports tournaments/winners, and important days.
3. Stay 100% faithful to facts, figures, and names present in the input items. Never invent numbers or dates.
4. For each selected item, return:
   - "id": short slug (e.g. "rbi-repo-rate-update")
   - "headline": crisp, exam-style headline (max 14 words)
   - "category": MUST be one of {json.dumps(categories)}
   - "exam_tag": one of "Bank", "SSC", or "Both"
   - "bullets": list of 2 to 3 crisp, high-yield short bullet points (max 22 words each) containing key facts, figures, ministries, or institutions
   - "static_gk": 1 short static GK revision line related to the organization/state/country (e.g. "RBI HQ: Mumbai | Established: 1 April 1935") or "" if not needed
   - "source": exact source name from input
   - "url": exact URL from input

Return ONLY a valid JSON object with a single key "items" containing the array.

RAW NEWS INPUT:
{json.dumps(raw_items[:70], ensure_ascii=False)}
""".strip()


def call_gemini(api_key: str, prompt: str, categories: list[str]) -> list[dict]:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    candidates = list(PREFERRED_GEMINI_MODELS)
    tried = set()
    last_err = None

    for pass_num in range(2):
        for model in candidates:
            if model in tried:
                continue
            tried.add(model)
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            try:
                resp = requests.post(endpoint, json=payload, timeout=90)
                if resp.status_code == 404:
                    print(f"[INFO] Model {model} not found (404), trying next...", file=sys.stderr)
                    continue
                if not resp.ok:
                    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
                body = resp.json()
                text = body["candidates"][0]["content"]["parts"][0]["text"]
                parsed = parse_json_safely(text)
                raw_list = parsed if isinstance(parsed, list) else parsed.get("items", [])
                items = normalize_items(raw_list, categories)
                if items:
                    print(f"[OK] Generated {len(items)} flashcards using Gemini ({model})")
                    return items
            except Exception as exc:
                last_err = exc
                print(f"[WARN] Gemini model {model} failed: {exc}", file=sys.stderr)

        if pass_num == 0:
            discovered = discover_flash_models(api_key)
            candidates = [m for m in discovered if m not in tried]
            if not candidates:
                break

    raise RuntimeError(f"All Gemini models failed. Last error: {last_err}")


def update_index(target_date: str):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if INDEX_FILE.exists():
        index_data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    else:
        index_data = {"daily_dates": [], "monthly_compilations": []}

    dates = set(index_data.get("daily_dates", []))
    dates.add(target_date)
    index_data["daily_dates"] = sorted(dates, reverse=True)
    index_data["last_updated_ist"] = datetime.datetime.now(IST).isoformat()
    INDEX_FILE.write_text(json.dumps(index_data, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="Target date YYYY-MM-DD (defaults to today in IST)")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY environment variable is not set in GitHub Secrets.", file=sys.stderr)
        sys.exit(1)

    target_date = args.date or datetime.datetime.now(IST).strftime("%Y-%m-%d")
    config = load_config()

    raw_items = fetch_rss_items()
    if not raw_items:
        print("ERROR: Could not fetch any RSS items.", file=sys.stderr)
        sys.exit(1)

    print(f"[INFO] Fetched {len(raw_items)} raw RSS items for {target_date}")
    prompt = build_prompt(raw_items, target_date, config["categories"])
    curated = call_gemini(api_key, prompt, config["categories"])

    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    out_file = DAILY_DIR / f"{target_date}.json"
    out_payload = {
        "date": target_date,
        "generated_at_ist": datetime.datetime.now(IST).isoformat(),
        "total_items": len(curated),
        "items": curated,
    }
    out_file.write_text(json.dumps(out_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    update_index(target_date)
    print(f"[DONE] Saved {out_file}")


if __name__ == "__main__":
    main()
