"""Settings endpoints with secret masking and dynamic scheduler reconfiguration."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.security import record_audit, require_auth
from database.db import get_db
from models.schemas import SettingBatchUpdate
from services.monitor_service import monitor_manager
from services.settings_service import get_masked_settings, save_settings

router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(require_auth)])


@router.get("")
def read_settings(db: Session = Depends(get_db)) -> dict:
    return {"settings": get_masked_settings(db)}


@router.put("")
def update_settings(payload: SettingBatchUpdate, db: Session = Depends(get_db)) -> dict:
    result = save_settings(db, payload.settings)
    if "MONITOR_INTERVAL_MINUTES" in payload.settings:
        try:
            mins = int(payload.settings["MONITOR_INTERVAL_MINUTES"])
            monitor_manager.reschedule(mins)
        except ValueError:
            pass
    record_audit(db, action="settings_updated", resource="config_settings", details={"keys": result["updated"]})
    return {"ok": True, **result, "settings": get_masked_settings(db)}
