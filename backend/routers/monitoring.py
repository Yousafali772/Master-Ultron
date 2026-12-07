"""Monitoring, SEO inspection, alerts, and audit log endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.security import require_auth
from database.db import AuditLog, MonitorAlert, MonitorTarget, get_db
from integrations.seo_web_monitor import inspect_website
from models.schemas import MonitorTargetCreate
from services.monitor_service import monitor_manager, run_monitor_cycle

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"], dependencies=[Depends(require_auth)])


@router.get("/targets")
def list_targets(db: Session = Depends(get_db)) -> dict:
    rows = db.query(MonitorTarget).all()
    return {
        "scheduler_active": monitor_manager.is_running,
        "last_run_at": monitor_manager.last_run_at,
        "targets": [
            {
                "id": r.id,
                "name": r.name,
                "url": r.url,
                "target_type": r.target_type,
                "interval_minutes": r.interval_minutes,
                "enabled": r.enabled,
                "last_checked_at": r.last_checked_at.isoformat() if r.last_checked_at else None,
                "last_status": r.last_status,
                "last_http_code": r.last_http_code,
                "last_latency_ms": r.last_latency_ms,
                "last_error": r.last_error,
            }
            for r in rows
        ],
    }


@router.post("/targets")
def create_target(payload: MonitorTargetCreate, db: Session = Depends(get_db)) -> dict:
    row = MonitorTarget(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "id": row.id}


@router.delete("/targets/{target_id}")
def delete_target(target_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.query(MonitorTarget).filter(MonitorTarget.id == target_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Monitor target not found")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.post("/run-now")
async def trigger_monitor_run(db: Session = Depends(get_db)) -> dict:
    return await run_monitor_cycle(db)


@router.post("/inspect")
async def inspect_url(url: str, check_links: bool = True) -> dict:
    return await inspect_website(url, check_links=check_links)


@router.get("/alerts")
def list_alerts(resolved: bool | None = None, db: Session = Depends(get_db)) -> dict:
    q = db.query(MonitorAlert)
    if resolved is not None:
        q = q.filter(MonitorAlert.resolved == resolved)
    rows = q.order_by(MonitorAlert.created_at.desc()).limit(50).all()
    return {
        "alerts": [
            {
                "id": a.id,
                "severity": a.severity,
                "title": a.title,
                "message": a.message,
                "resolved": a.resolved,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in rows
        ]
    }


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.query(MonitorAlert).filter(MonitorAlert.id == alert_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Alert not found")
    row.resolved = True
    db.commit()
    return {"ok": True}


@router.get("/audit")
def list_audit_logs(limit: int = 50, db: Session = Depends(get_db)) -> dict:
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return {
        "logs": [
            {
                "id": l.id,
                "actor": l.actor,
                "action": l.action,
                "resource": l.resource,
                "status": l.status,
                "details_json": l.details_json,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in rows
        ]
    }
