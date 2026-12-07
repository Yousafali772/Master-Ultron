"""Background monitoring scheduler (APScheduler) with retries, alerts, and audit logging."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from database.db import MonitorAlert, MonitorTarget, SessionLocal
from integrations.seo_web_monitor import inspect_website
from services.settings_service import get_setting

logger = logging.getLogger("ultron.monitor")


class MonitoringManager:
    def __init__(self) -> None:
        self.scheduler = AsyncIOScheduler()
        self.is_running = False
        self.last_run_at: str | None = None

    def start(self) -> None:
        if self.is_running:
            return
        db = SessionLocal()
        try:
            interval = int(get_setting(db, "MONITOR_INTERVAL_MINUTES", "15") or "15")
        except ValueError:
            interval = 15
        finally:
            db.close()

        self.scheduler.add_job(
            self.run_all_checks_job,
            "interval",
            minutes=max(1, interval),
            id="ultron_monitor_cycle",
            replace_existing=True,
        )
        self.scheduler.start()
        self.is_running = True
        logger.info("ULTRON monitoring scheduler started (interval=%sm)", interval)

    def stop(self) -> None:
        if self.is_running:
            self.scheduler.shutdown(wait=False)
            self.is_running = False

    def reschedule(self, interval_minutes: int) -> None:
        if self.is_running:
            self.scheduler.reschedule_job(
                "ultron_monitor_cycle",
                trigger="interval",
                minutes=max(1, interval_minutes),
            )

    async def run_all_checks_job(self) -> dict[str, Any]:
        db = SessionLocal()
        try:
            return await run_monitor_cycle(db)
        finally:
            db.close()


monitor_manager = MonitoringManager()


async def run_monitor_cycle(db: Session) -> dict[str, Any]:
    targets = db.query(MonitorTarget).filter(MonitorTarget.enabled == True).all()  # noqa: E712
    results: list[dict[str, Any]] = []

    for target in targets:
        attempt = 0
        report: dict[str, Any] = {}
        while attempt < 2:
            attempt += 1
            report = await inspect_website(target.url, check_links=(target.target_type == "seo"))
            if report.get("ok"):
                break
            await asyncio.sleep(1)

        target.last_checked_at = datetime.now(timezone.utc)
        target.last_http_code = report.get("status_code")
        target.last_latency_ms = report.get("latency_ms")
        target.last_status = "healthy" if report.get("ok") else "down"
        target.last_error = report.get("error") or ("; ".join(report.get("issues", [])) or None)

        if not report.get("ok"):
            db.add(
                MonitorAlert(
                    target_id=target.id,
                    severity="critical",
                    title=f"{target.name} health issue",
                    message=target.last_error or "Target unreachable",
                )
            )
        elif report.get("issues"):
            db.add(
                MonitorAlert(
                    target_id=target.id,
                    severity="warning",
                    title=f"{target.name} SEO/SSL warnings",
                    message="; ".join(report["issues"]),
                )
            )

        results.append(
            {
                "id": target.id,
                "name": target.name,
                "url": target.url,
                "status": target.last_status,
                "status_code": target.last_http_code,
                "latency_ms": target.last_latency_ms,
                "issues": report.get("issues", []),
            }
        )

    db.commit()
    monitor_manager.last_run_at = datetime.now(timezone.utc).isoformat()
    return {"checked": len(results), "results": results, "ran_at": monitor_manager.last_run_at}
