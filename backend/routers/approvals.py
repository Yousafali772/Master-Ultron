"""Approval queue endpoints for sensitive external actions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.security import require_auth
from database.db import get_db
from models.schemas import ApprovalCreate, ApprovalDecision
from services.approval_service import create_approval_request, decide_approval, list_approvals

router = APIRouter(prefix="/api/approvals", tags=["approvals"], dependencies=[Depends(require_auth)])


@router.get("")
def get_approvals(status: str | None = None, db: Session = Depends(get_db)) -> dict:
    return {"approvals": list_approvals(db, status_filter=status)}


@router.post("")
def queue_approval(payload: ApprovalCreate, db: Session = Depends(get_db)) -> dict:
    req = create_approval_request(
        db,
        action_type=payload.action_type,
        title=payload.title,
        summary=payload.summary,
        payload=payload.payload,
        requested_by="boss",
    )
    return {"ok": True, "approval": req}


@router.post("/{approval_id}/decide")
async def decide(approval_id: int, payload: ApprovalDecision, db: Session = Depends(get_db)) -> dict:
    res = await decide_approval(db, approval_id=approval_id, decision=payload.decision, note=payload.note)
    if not res:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return {"ok": True, "approval": res}
