"""WordPress REST API integration via Application Password."""

from __future__ import annotations

import base64
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, set_integration_test_result


def _wp_headers(db: Session) -> tuple[str, dict[str, str]] | None:
    url = get_setting(db, "WORDPRESS_SITE_URL").rstrip("/")
    user = get_setting(db, "WORDPRESS_USERNAME")
    app_pw = get_setting(db, "WORDPRESS_APPLICATION_PASSWORD")
    if not url or not user or not app_pw:
        return None
    token = base64.b64encode(f"{user}:{app_pw}".encode("utf-8")).decode("ascii")
    return url, {"Authorization": f"Basic {token}"}


async def fetch_wordpress_summary(db: Session) -> dict[str, Any]:
    creds = _wp_headers(db)
    if not creds:
        return awaiting_config(
            "WordPress REST API",
            ["WORDPRESS_SITE_URL", "WORDPRESS_USERNAME", "WORDPRESS_APPLICATION_PASSWORD"],
        )
    site_url, headers = creds
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            me_r = await client.get(f"{site_url}/wp-json/wp/v2/users/me", headers=headers)
            if me_r.status_code != 200:
                set_integration_test_result(db, "wordpress", False, f"HTTP {me_r.status_code}")
                return {"ok": False, "status": "error", "error": me_r.text[:300]}
            posts_r = await client.get(f"{site_url}/wp-json/wp/v2/posts?per_page=10", headers=headers)
            pages_r = await client.get(f"{site_url}/wp-json/wp/v2/pages?per_page=10", headers=headers)

        set_integration_test_result(db, "wordpress", True)
        return {
            "ok": True,
            "site_url": site_url,
            "user": me_r.json().get("name"),
            "posts": [
                {"id": p.get("id"), "title": p.get("title", {}).get("rendered"), "status": p.get("status"), "link": p.get("link")}
                for p in (posts_r.json() if posts_r.status_code == 200 else [])
            ],
            "pages": [
                {"id": p.get("id"), "title": p.get("title", {}).get("rendered"), "status": p.get("status"), "link": p.get("link")}
                for p in (pages_r.json() if pages_r.status_code == 200 else [])
            ],
        }
    except Exception as exc:
        set_integration_test_result(db, "wordpress", False, str(exc))
        return {"ok": False, "status": "error", "error": str(exc)}


async def update_wordpress_post(
    db: Session,
    post_id: int,
    title: Optional[str] = None,
    content: Optional[str] = None,
) -> dict[str, Any]:
    creds = _wp_headers(db)
    if not creds:
        return awaiting_config("WordPress REST API", ["WORDPRESS_SITE_URL", "WORDPRESS_USERNAME", "WORDPRESS_APPLICATION_PASSWORD"])
    site_url, headers = creds
    payload: dict[str, Any] = {}
    if title is not None:
        payload["title"] = title
    if content is not None:
        payload["content"] = content
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(f"{site_url}/wp-json/wp/v2/posts/{post_id}", headers=headers, json=payload)
    if resp.status_code not in (200, 201):
        return {"ok": False, "error": resp.text[:300]}
    return {"ok": True, "post": resp.json()}
