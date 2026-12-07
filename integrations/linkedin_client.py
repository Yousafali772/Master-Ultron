"""LinkedIn OAuth and approved API integration."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, save_settings, set_integration_test_result


def get_linkedin_oauth_url(db: Session) -> dict[str, Any]:
    client_id = get_setting(db, "LINKEDIN_CLIENT_ID")
    redirect_uri = get_setting(db, "LINKEDIN_REDIRECT_URI", "http://localhost:8000/api/integrations/linkedin/callback")
    if not client_id:
        return awaiting_config("LinkedIn OAuth", ["LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET"])
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": "openid profile email w_member_social",
    }
    return {"ok": True, "auth_url": f"https://www.linkedin.com/oauth/v2/authorization?{urlencode(params)}"}


async def exchange_linkedin_code(db: Session, code: str) -> dict[str, Any]:
    client_id = get_setting(db, "LINKEDIN_CLIENT_ID")
    client_secret = get_setting(db, "LINKEDIN_CLIENT_SECRET")
    redirect_uri = get_setting(db, "LINKEDIN_REDIRECT_URI", "http://localhost:8000/api/integrations/linkedin/callback")
    if not client_id or not client_secret:
        return awaiting_config("LinkedIn OAuth", ["LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET"])
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            "https://www.linkedin.com/oauth/v2/accessToken",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
    data = resp.json()
    if resp.status_code != 200 or not data.get("access_token"):
        set_integration_test_result(db, "linkedin", False, resp.text[:250])
        return {"ok": False, "error": data}
    save_settings(db, {"LINKEDIN_ACCESS_TOKEN": data["access_token"]})
    set_integration_test_result(db, "linkedin", True)
    return {"ok": True, "message": "LinkedIn connected successfully."}


async def fetch_linkedin_profile(db: Session) -> dict[str, Any]:
    token = get_setting(db, "LINKEDIN_ACCESS_TOKEN")
    if not token:
        return awaiting_config("LinkedIn API", ["LINKEDIN_ACCESS_TOKEN"])
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                "https://api.linkedin.com/v2/userinfo",
                headers={"Authorization": f"Bearer {token}"},
            )
        if resp.status_code != 200:
            set_integration_test_result(db, "linkedin", False, resp.text[:250])
            return {"ok": False, "status": "error", "error": resp.text[:300]}
        set_integration_test_result(db, "linkedin", True)
        return {"ok": True, "profile": resp.json()}
    except Exception as exc:
        set_integration_test_result(db, "linkedin", False, str(exc))
        return {"ok": False, "status": "error", "error": str(exc)}
