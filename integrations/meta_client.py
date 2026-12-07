"""Meta Graph API & Marketing API integration (Facebook Pages & Ads Insights)."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, set_integration_test_result

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


async def fetch_meta_overview(db: Session) -> dict[str, Any]:
    token = get_setting(db, "META_ACCESS_TOKEN")
    page_id = get_setting(db, "META_PAGE_ID")
    ad_account = get_setting(db, "META_AD_ACCOUNT_ID")
    if not token:
        return awaiting_config("Meta Graph & Marketing API", ["META_ACCESS_TOKEN"])

    result: dict[str, Any] = {"ok": True, "page": None, "campaigns": []}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            me_r = await client.get(f"{GRAPH_API_BASE}/me", params={"access_token": token, "fields": "id,name"})
            if me_r.status_code != 200:
                set_integration_test_result(db, "meta", False, me_r.text[:250])
                return {"ok": False, "status": "error", "error": me_r.text[:300]}
            result["account"] = me_r.json()

            if page_id:
                p_r = await client.get(
                    f"{GRAPH_API_BASE}/{page_id}",
                    params={"access_token": token, "fields": "id,name,fan_count,followers_count"},
                )
                if p_r.status_code == 200:
                    result["page"] = p_r.json()

            if ad_account:
                act = ad_account if ad_account.startswith("act_") else f"act_{ad_account}"
                ads_r = await client.get(
                    f"{GRAPH_API_BASE}/{act}/campaigns",
                    params={
                        "access_token": token,
                        "fields": "id,name,status,objective,daily_budget",
                        "limit": 15,
                    },
                )
                if ads_r.status_code == 200:
                    result["campaigns"] = ads_r.json().get("data", [])

        set_integration_test_result(db, "meta", True)
        return result
    except Exception as exc:
        set_integration_test_result(db, "meta", False, str(exc))
        return {"ok": False, "status": "error", "error": str(exc)}


async def publish_facebook_post(db: Session, message: str) -> dict[str, Any]:
    token = get_setting(db, "META_ACCESS_TOKEN")
    page_id = get_setting(db, "META_PAGE_ID")
    if not token or not page_id:
        return awaiting_config("Meta Page Publishing", ["META_ACCESS_TOKEN", "META_PAGE_ID"])
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            f"{GRAPH_API_BASE}/{page_id}/feed",
            data={"message": message, "access_token": token},
        )
    if resp.status_code != 200:
        return {"ok": False, "error": resp.text}
    return {"ok": True, "data": resp.json()}


def build_fb_ads_library_url(keyword: str, country: str = "PK") -> str:
    return (
        "https://www.facebook.com/ads/library/"
        f"?active_status=active&ad_type=all&country={quote_plus(country)}&q={quote_plus(keyword)}"
    )
