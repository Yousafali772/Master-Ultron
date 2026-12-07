"""Daily Morning Briefing compiler (written + spoken form from real connected data)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from database.db import BusinessLead, DropshipProduct, FinanceRecord, MonitorAlert
from integrations.google_suite import (
    fetch_recent_emails,
    fetch_todays_meetings,
    fetch_youtube_stats,
)
from integrations.meta_client import fetch_meta_overview
from integrations.shopify_client import fetch_shopify_store_summary
from integrations.stocks_weather_client import fetch_stock_quote, fetch_weather
from services.tasks_service import tasks_service


async def generate_morning_briefing(db: Session) -> dict[str, Any]:
    tasks_data = tasks_service.list_tasks(completed=False)
    pending_tasks = tasks_data["tasks"]
    high_priority = [t for t in pending_tasks if t["priority"] == "high"]

    leads_new = db.query(BusinessLead).filter(BusinessLead.status == "new").count()
    pending_invoices = (
        db.query(FinanceRecord)
        .filter(FinanceRecord.record_type == "invoice", FinanceRecord.status == "pending")
        .all()
    )
    pending_invoice_total = sum(r.amount for r in pending_invoices)

    top_dropship = (
        db.query(DropshipProduct)
        .order_by(DropshipProduct.margin_percent.desc())
        .limit(3)
        .all()
    )
    open_alerts = db.query(MonitorAlert).filter(MonitorAlert.resolved == False).order_by(MonitorAlert.created_at.desc()).limit(5).all()  # noqa: E712

    emails = await fetch_recent_emails(db, max_results=5)
    meetings = await fetch_todays_meetings(db)
    youtube = await fetch_youtube_stats(db)
    meta = await fetch_meta_overview(db)
    panel_craft = await fetch_shopify_store_summary(db, "panel_craft")
    marblous = await fetch_shopify_store_summary(db, "marblous")
    weather = await fetch_weather(db)
    stock = await fetch_stock_quote(db, "SPY")

    # Build concise spoken Hinglish script using ONLY verified live/local numbers
    spoken_parts = [
        f"Assalam-o-Alaikum Boss! Aaj {datetime.now().strftime('%A, %d %B %Y')} ki ULTRON Morning Briefing hazir hai."
    ]
    spoken_parts.append(
        f"Tasks.md ke mutabiq aapke {tasks_data['pending_count']} tasks pending hain, jin mein {len(high_priority)} high priority hain."
    )
    if leads_new:
        spoken_parts.append(f"WebRyva agency mein {leads_new} naye client leads review ke liye hain.")
    if pending_invoices:
        spoken_parts.append(f"{len(pending_invoices)} pending invoices hain, total {pending_invoice_total:,.0f} PKR.")

    if panel_craft.get("ok"):
        spoken_parts.append(
            f"The Panel Craft par {panel_craft['recent_orders_count']} recent orders aur {panel_craft['unfulfilled_orders']} unfulfilled orders hain."
        )
    if marblous.get("ok"):
        spoken_parts.append(
            f"Marblous par {marblous['recent_orders_count']} recent orders aur {marblous['unfulfilled_orders']} unfulfilled orders hain."
        )
    if meetings.get("ok"):
        spoken_parts.append(f"Aaj Google Calendar par {len(meetings.get('meetings', []))} meetings scheduled hain.")
    if emails.get("ok"):
        spoken_parts.append(f"Inbox mein {len(emails.get('emails', []))} recent emails aaye hain.")
    if weather.get("ok"):
        spoken_parts.append(f"{weather['city']} ka weather {weather['temp_c']}°C ({weather['condition']}) hai.")
    if open_alerts:
        spoken_parts.append(f"Alert: Website monitoring mein {len(open_alerts)} active alerts hain.")
    else:
        spoken_parts.append("Websites monitoring mein koi critical active alert nahi hai.")

    spoken_text = " ".join(spoken_parts)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "spoken_script": spoken_text,
        "sections": {
            "tasks": {
                "pending_count": tasks_data["pending_count"],
                "high_priority": high_priority[:5],
                "upcoming": pending_tasks[:8],
            },
            "webrayva": {
                "new_leads_count": leads_new,
                "pending_invoices_count": len(pending_invoices),
                "pending_invoices_total": pending_invoice_total,
            },
            "shopify": {
                "the_panel_craft": panel_craft,
                "marblous": marblous,
            },
            "dropshipping_opportunities": [
                {
                    "id": d.id,
                    "supplier": d.supplier,
                    "title": d.title,
                    "margin_percent": d.margin_percent,
                }
                for d in top_dropship
            ],
            "emails": emails,
            "meetings": meetings,
            "youtube": youtube,
            "meta": meta,
            "weather": weather,
            "stocks": stock,
            "alerts": [
                {
                    "id": a.id,
                    "severity": a.severity,
                    "title": a.title,
                    "message": a.message,
                }
                for a in open_alerts
            ],
        },
    }
