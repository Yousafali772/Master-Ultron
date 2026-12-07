"""Authentication & session endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from backend.security import create_access_token, is_auth_enabled, verify_password
from models.schemas import LoginRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/status")
def auth_status() -> dict[str, bool]:
    return {"auth_required": is_auth_enabled()}


@router.post("/login")
def login(payload: LoginRequest) -> dict[str, str | bool]:
    if not verify_password(payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect password, Boss.",
        )
    token = create_access_token(subject="boss")
    return {"ok": True, "access_token": token, "token_type": "bearer"}
