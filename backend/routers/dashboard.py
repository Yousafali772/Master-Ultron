"""Dashboard overview and Daily Morning Briefing endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.security import require_auth
from database.db import (
    ApprovalRequest,
    BusinessLead,
    BusinessProject,
    DropshipProduct,
    FinanceRecord,
    MonitorAlert,
    MonitorTarget,
    get_db,
)
from services.briefing_service import generate_morning_briefing
from services.monitor_service import monitor_manager
from services.settings_service import get_voice_config, sync_integration_statuses
from services.tasks_service import tasks_service

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(require_auth)])


@router.get("/overview")
def dashboard_overview(db: Session = Depends(get_db)) -> dict:
    tasks_info = tasks_service.list_tasks()
    integrations = sync_integration_statuses(db)
    voice_cfg = get_voice_config(db)

    leads_total = db.query(BusinessLead).count()
    leads_new = db.query(BusinessLead).filter(BusinessLead.status == "new").count()
    projects_active = db.query(BusinessProject).filter(BusinessProject.status == "active").count()
    dropship_count = db.query(DropshipProduct).count()

    actual_income = sum(
        r.amount
        for r in db.query(FinanceRecord)
        .filter(FinanceRecord.record_type == "income", FinanceRecord.is_estimate == False)  # noqa: E712
        .all()
    )
    actual_expenses = sum(
        r.amount
        for r in db.query(FinanceRecord)
        .filter(FinanceRecord.record_type.in_(["expense", "ad_spend"]), FinanceRecord.is_estimate == False)  # noqa: E712
        .all()
    )
    pending_invoices = sum(
        r.amount
        for r in db.query(FinanceRecord)
        .filter(FinanceRecord.record_type == "invoice", FinanceRecord.status == "pending")
        .all()
    )

    open_alerts = db.query(MonitorAlert).filter(MonitorAlert.resolved == False).count()  # noqa: E712
    monitor_targets = db.query(MonitorTarget).count()
    pending_approvals = db.query(ApprovalRequest).filter(ApprovalRequest.status == "pending").count()

    return {
        "status": "ONLINE",
        "server_time_utc": datetime.now(timezone.utc).isoformat(),
        "scheduler_active": monitor_manager.is_running,
        "last_monitor_run": monitor_manager.last_run_at,
        "tasks": {
            "total": tasks_info["total"],
            "pending": tasks_info["pending_count"],
            "completed": tasks_info["completed_count"],
            "template_created": tasks_info["template_created"],
            "top_pending": [t for t in tasks_info["tasks"] if not t["completed"]][:6],
        },
        "integrations": integrations,
        "voice": voice_cfg,
        "business": {
            "webrayva_leads": leads_total,
            "webrayva_new_leads": leads_new,
            "active_projects": projects_active,
            "dropship_products": dropship_count,
            "actual_income": round(actual_income, 2),
            "actual_expenses": round(actual_expenses, 2),
            "net_actual_profit": round(actual_income - actual_expenses, 2),
            "pending_invoices": round(pending_invoices, 2),
        },
        "monitoring": {
            "targets_count": monitor_targets,
            "open_alerts": open_alerts,
            "pending_approvals": pending_approvals,
        },
    }


@router.get("/briefing")
async def morning_briefing(db: Session = Depends(get_db)) -> dict:
    return await generate_morning_briefing(db)
