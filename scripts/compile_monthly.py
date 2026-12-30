#!/usr/bin/env python3
"""
Automated End-of-Month Current Affairs Compiler & PDF Generator (Gemini API).
Merges all daily JSON files for a given month (defaults to previous calendar month in IST),
groups them by Bank/SSC category, generates Top Exam Highlights via Gemini API,
writes data/monthly/YYYY-MM.json, builds pdfs/YYYY-MM.pdf, and updates data/index.json.
"""

import argparse
import datetime
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DAILY_DIR = DATA_DIR / "daily"
MONTHLY_DIR = DATA_DIR / "monthly"
PDF_DIR = ROOT / "pdfs"
INDEX_FILE = DATA_DIR / "index.json"
CONFIG_FILE = ROOT / "config.json"

IST = ZoneInfo("Asia/Kolkata")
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
        "tagline": "Daily Short Current Affairs & Monthly Capsules for Bank & SSC Aspirants",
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


def previous_month_str() -> str:
    now = datetime.datetime.now(IST)
    first_of_this_month = now.replace(day=1)
    last_of_prev = first_of_this_month - datetime.timedelta(days=1)
    return last_of_prev.strftime("%Y-%m")


def month_label(ym: str) -> str:
    dt = datetime.datetime.strptime(ym, "%Y-%m")
    return dt.strftime("%B %Y")


def escape_xml(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def parse_json_safely(raw_text: str):
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def generate_top_highlights(api_key: str, all_items: list[dict], label: str) -> list[str]:
    if not api_key or not all_items:
        return []
    headlines = [f"- [{it.get('category')}] {it.get('headline')}" for it in all_items[:120]]
    prompt = f"""
You are a Bank & SSC General Awareness editor.
From these {label} headlines, write 8 to 10 ultra-crisp one-line "Top Must-Revise Highlights" for exam revision.
Return ONLY valid JSON: {{"highlights": ["...", "..."]}}.

HEADLINES:
{chr(10).join(headlines)}
""".strip()

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    for model in PREFERRED_GEMINI_MODELS:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            resp = requests.post(url, json=payload, timeout=60)
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = parse_json_safely(text)
            highlights = parsed if isinstance(parsed, list) else parsed.get("highlights", [])
            if isinstance(highlights, list):
                return [str(h).strip() for h in highlights[:10] if str(h).strip()]
        except Exception as exc:
            print(f"[WARN] Gemini highlights failed on {model}: {exc}", file=sys.stderr)
    return []


def build_pdf(pdf_path: Path, config: dict, label: str, grouped: dict, highlights: list[str], total_items: int, days_covered: int):
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    site_name = config.get("siteName", "GAflashcard")
    tagline = config.get("tagline", "Monthly Current Affairs Compilation")
    day_word = "Day" if days_covered == 1 else "Days"

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title=f"{site_name} - {label} Current Affairs Capsule",
        author=site_name,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], fontSize=20, leading=24, textColor=colors.HexColor("#1d4ed8"), spaceAfter=4)
    subtitle_style = ParagraphStyle("SubCustom", parent=styles["Normal"], fontSize=10, leading=14, textColor=colors.HexColor("#475569"), spaceAfter=12)
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontSize=13, leading=16, textColor=colors.HexColor("#0f172a"), spaceBefore=12, spaceAfter=6)
    item_head_style = ParagraphStyle("ItemHead", parent=styles["Normal"], fontSize=10.5, leading=14, textColor=colors.HexColor("#111827"), spaceBefore=6, spaceAfter=2)
    bullet_style = ParagraphStyle("BulletCustom", parent=styles["Normal"], fontSize=9.5, leading=13, leftIndent=12, textColor=colors.HexColor("#1f2937"), spaceAfter=2)
    static_style = ParagraphStyle("StaticCustom", parent=styles["Normal"], fontSize=8.8, leading=12, leftIndent=12, textColor=colors.HexColor("#92400e"), spaceAfter=4)

    story = []
    story.append(Paragraph(f"{escape_xml(site_name)} &mdash; {escape_xml(label)} Capsule", title_style))
    story.append(Paragraph(f"{escape_xml(tagline)} | {total_items} Exam Items across {days_covered} {day_word}", subtitle_style))

    summary_rows = [["Category", "Items"]]
    for cat, items in grouped.items():
        if items:
            summary_rows.append([cat, str(len(items))])
    tbl = Table(summary_rows, colWidths=[125 * mm, 45 * mm], hAlign="LEFT")
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d4ed8")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f8fafc"), colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 10))

    if highlights:
        story.append(Paragraph("Top Must-Revise Highlights", h2_style))
        for h in highlights:
            story.append(Paragraph(f"&bull; {escape_xml(h)}", bullet_style))
        story.append(Spacer(1, 6))

    for cat, items in grouped.items():
        if not items:
            continue
        story.append(Paragraph(f"{escape_xml(cat)} ({len(items)})", h2_style))
        for idx, it in enumerate(items, 1):
            exam_tag = it.get("exam_tag", "Both")
            date_str = it.get("date", "")
            story.append(Paragraph(
                f"<b>{idx}. {escape_xml(it.get('headline'))}</b> <font color='#64748b' size='8.5'>[{escape_xml(date_str)} | {escape_xml(exam_tag)}]</font>",
                item_head_style,
            ))
            for b in it.get("bullets", []):
                story.append(Paragraph(f"&bull; {escape_xml(b)}", bullet_style))
            if it.get("static_gk"):
                story.append(Paragraph(f"<i>Static GK:</i> {escape_xml(it.get('static_gk'))}", static_style))

    def draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(16 * mm, 10 * mm, f"{site_name} | {label} Current Affairs Compilation")
        canvas.drawRightString(A4[0] - 16 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", help="Target month YYYY-MM (defaults to previous calendar month in IST)")
    parser.add_argument("--no-ai", action="store_true", help="Skip Gemini highlights call")
    args = parser.parse_args()

    target_month = args.month or previous_month_str()
    label = month_label(target_month)
    config = load_config()

    daily_files = sorted(DAILY_DIR.glob(f"{target_month}-*.json"))
    if not daily_files:
        print(f"[INFO] No daily news files found for {target_month}. Skipping compilation.")
        return

    grouped = defaultdict(list)
    all_items = []
    seen_headlines = set()

    for df in daily_files:
        data = json.loads(df.read_text(encoding="utf-8"))
        d_str = data.get("date", df.stem)
        for item in data.get("items", []):
            norm = (item.get("headline") or "").strip().lower()
            if not norm or norm in seen_headlines:
                continue
            seen_headlines.add(norm)
            item_copy = dict(item)
            item_copy["date"] = d_str
            cat = item_copy.get("category") or "National"
            grouped[cat].append(item_copy)
            all_items.append(item_copy)

    ordered_grouped = {}
    for cat in config.get("categories", []):
        if grouped.get(cat):
            ordered_grouped[cat] = grouped[cat]
    for cat, items in grouped.items():
        if cat not in ordered_grouped and items:
            ordered_grouped[cat] = items

    api_key = "" if args.no_ai else os.environ.get("GEMINI_API_KEY", "").strip()
    highlights = generate_top_highlights(api_key, all_items, label)

    pdf_rel = f"pdfs/{target_month}.pdf"
    pdf_path = ROOT / pdf_rel
    build_pdf(pdf_path, config, label, ordered_grouped, highlights, len(all_items), len(daily_files))

    MONTHLY_DIR.mkdir(parents=True, exist_ok=True)
    monthly_file = MONTHLY_DIR / f"{target_month}.json"
    monthly_payload = {
        "month": target_month,
        "label": label,
        "generated_at_ist": datetime.datetime.now(IST).isoformat(),
        "days_covered": len(daily_files),
        "total_items": len(all_items),
        "pdf_path": pdf_rel,
        "top_highlights": highlights,
        "categories": ordered_grouped,
    }
    monthly_file.write_text(json.dumps(monthly_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if INDEX_FILE.exists():
        index_data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    else:
        index_data = {"daily_dates": [], "monthly_compilations": []}

    existing = [m for m in index_data.get("monthly_compilations", []) if m.get("month") != target_month]
    existing.append({
        "month": target_month,
        "label": label,
        "total_items": len(all_items),
        "days_covered": len(daily_files),
        "pdf_path": pdf_rel,
    })
    existing.sort(key=lambda x: x["month"], reverse=True)
    index_data["monthly_compilations"] = existing
    index_data["last_updated_ist"] = datetime.datetime.now(IST).isoformat()
    INDEX_FILE.write_text(json.dumps(index_data, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[DONE] Compiled {monthly_file} and generated {pdf_path}")


if __name__ == "__main__":
    main()
