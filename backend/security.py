"""Security utilities: encryption, masking, JWT auth, rate limiting, and audit logs."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.config import get_encryption_key, get_env, get_secret_key

_bearer_scheme = HTTPBearer(auto_error=False)


def _get_fernet() -> Fernet:
    raw_key = get_encryption_key().encode("utf-8")
    try:
        return Fernet(raw_key)
    except Exception:
        # Derive a valid 32-byte URL-safe base64 Fernet key if user provided an arbitrary passphrase
        digest = hashlib.sha256(raw_key).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_value(value: str) -> str:
    if not value:
        return ""
    return _get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_value(token: str) -> str:
    if not token:
        return ""
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return ""


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 6:
        return "*" * len(value)
    return f"{value[:3]}{'*' * min(12, len(value) - 6)}{value[-3:]}"


def create_access_token(subject: str = "boss", expires_hours: int = 24) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=expires_hours)).timestamp()),
    }
    return jwt.encode(payload, get_secret_key(), algorithm="HS256")


def verify_access_token(token: str) -> Optional[dict[str, Any]]:
    try:
        return jwt.decode(token, get_secret_key(), algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def is_auth_enabled() -> bool:
    return bool(get_env("ADMIN_PASSWORD", ""))


def verify_password(plain_password: str) -> bool:
    configured = get_env("ADMIN_PASSWORD", "")
    if not configured:
        return True
    return plain_password == configured


def require_auth(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> str:
    """Enforce JWT auth when ADMIN_PASSWORD is set; allow local open mode otherwise."""
    if not is_auth_enabled():
        return "boss"
    token = credentials.credentials if credentials else request.query_params.get("token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required, Boss.",
        )
    payload = verify_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        )
    return str(payload.get("sub", "boss"))


class SlidingWindowRateLimiter:
    """Lightweight per-IP rate limiter for API protection."""

    def __init__(self, max_requests: int = 180, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        bucket = self._hits[client_key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait a few seconds.",
            )
        bucket.append(now)


rate_limiter = SlidingWindowRateLimiter(max_requests=240, window_seconds=60)


def check_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "local"
    rate_limiter.check(client_ip)


def record_audit(
    db: Session,
    action: str,
    resource: str,
    status_str: str = "success",
    details: Optional[dict[str, Any]] = None,
    actor: str = "boss",
    ip_address: str = "local",
) -> None:
    from database.db import AuditLog

    entry = AuditLog(
        actor=actor,
        action=action,
        resource=resource,
        status=status_str,
        details_json=json.dumps(details or {}, default=str),
        ip_address=ip_address,
    )
    db.add(entry)
    db.commit()
