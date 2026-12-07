"""Human-in-the-loop approval queue for sensitive business and code operations."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.security import record_audit
from database.db import ApprovalRequest


SENSITIVE_ACTION_TYPES = {
    "send_email",
    "send_whatsapp",
    "publish_social_post",
    "spend_ad_budget",
    "modify_live_website",
    "deploy_code",
    "delete_record",
    "sensitive_business_action",
}


def create_approval_request(
    db: Session,
    action_type: str,
    title: str,
    summary: str,
    payload: dict[str, Any],
    requested_by: str = "ultron",
) -> dict[str, Any]:
    req = ApprovalRequest(
        action_type=action_type,
        title=title,
        summary=summary,
        payload_json=json.dumps(payload, default=str),
        status="pending",
        requested_by=requested_by,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    record_audit(
        db,
        action="approval_requested",
        resource=f"{action_type}:{req.id}",
        status_str="pending",
        details={"title": title},
    )
    return serialize_approval(req)


def serialize_approval(req: ApprovalRequest) -> dict[str, Any]:
    try:
        payload = json.loads(req.payload_json or "{}")
    except json.JSONDecodeError:
        payload = {}
    return {
        "id": req.id,
        "action_type": req.action_type,
        "title": req.title,
        "summary": req.summary,
        "payload": payload,
        "status": req.status,
        "requested_by": req.requested_by,
        "decision_note": req.decision_note,
        "execution_result": req.execution_result,
        "created_at": req.created_at.isoformat() if req.created_at else None,
        "decided_at": req.decided_at.isoformat() if req.decided_at else None,
    }


def list_approvals(db: Session, status_filter: str | None = None) -> list[dict[str, Any]]:
    q = db.query(ApprovalRequest)
    if status_filter:
        q = q.filter(ApprovalRequest.status == status_filter)
    rows = q.order_by(ApprovalRequest.created_at.desc()).limit(100).all()
    return [serialize_approval(r) for r in rows]


async def decide_approval(
    db: Session,
    approval_id: int,
    decision: str,
    note: str = "",
) -> dict[str, Any] | None:
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not req:
        return None
    if req.status != "pending":
        return serialize_approval(req)

    req.decided_at = datetime.now(timezone.utc)
    req.decision_note = note
    if decision == "reject":
        req.status = "rejected"
        db.commit()
        record_audit(db, action="approval_rejected", resource=f"{req.action_type}:{req.id}", status_str="rejected")
        return serialize_approval(req)

    req.status = "approved"
    db.commit()

    # Execute approved action safely via registered handlers
    try:
        payload = json.loads(req.payload_json or "{}")
    except json.JSONDecodeError:
        payload = {}

    result_msg = await _execute_approved_action(db, req.action_type, payload)
    req.status = "executed" if result_msg.get("ok", False) else "failed"
    req.execution_result = json.dumps(result_msg, default=str)
    db.commit()
    record_audit(
        db,
        action="approval_executed",
        resource=f"{req.action_type}:{req.id}",
        status_str=req.status,
        details=result_msg,
    )
    return serialize_approval(req)


async def _execute_approved_action(db: Session, action_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    if action_type == "send_whatsapp":
        from integrations.whatsapp_client import send_whatsapp_message

        return await send_whatsapp_message(
            db,
            to_phone=str(payload.get("to", "")),
            message=str(payload.get("message", "")),
        )
    if action_type == "send_email":
        from integrations.google_suite import send_gmail_message

        return await send_gmail_message(
            db,
            to=str(payload.get("to", "")),
            subject=str(payload.get("subject", "")),
            body=str(payload.get("body", "")),
        )
    if action_type == "publish_social_post":
        from integrations.meta_client import publish_facebook_post

        return await publish_facebook_post(db, message=str(payload.get("message", "")))
    if action_type == "modify_live_website":
        from integrations.wordpress_client import update_wordpress_post

        return await update_wordpress_post(
            db,
            post_id=int(payload.get("post_id", 0)),
            title=payload.get("title"),
            content=payload.get("content"),
        )
    return {
        "ok": True,
        "message": f"Approval recorded for {action_type}. Manual/external execution authorized.",
        "payload": payload,
    }
