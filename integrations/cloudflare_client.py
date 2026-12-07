"""Cloudflare API v4 integration for DNS, SSL, zones, and security monitoring."""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, set_integration_test_result

CF_BASE = "https://api.cloudflare.com/client/v4"


async def fetch_cloudflare_zones(db: Session) -> dict[str, Any]:
    token = get_setting(db, "CLOUDFLARE_API_TOKEN")
    if not token:
        return awaiting_config("Cloudflare API", ["CLOUDFLARE_API_TOKEN"])

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(f"{CF_BASE}/zones", headers=headers)
        data = resp.json()
        if resp.status_code != 200 or not data.get("success"):
            err = str(data.get("errors", resp.text))
            set_integration_test_result(db, "cloudflare", False, err[:250])
            return {"ok": False, "status": "error", "error": err}

        set_integration_test_result(db, "cloudflare", True)
        zones = [
            {
                "id": z.get("id"),
                "name": z.get("name"),
                "status": z.get("status"),
                "plan": z.get("plan", {}).get("name"),
                "name_servers": z.get("name_servers", []),
            }
            for z in data.get("result", [])
        ]
        return {"ok": True, "zones": zones}
    except Exception as exc:
        set_integration_test_result(db, "cloudflare", False, str(exc))
        return {"ok": False, "status": "error", "error": str(exc)}
