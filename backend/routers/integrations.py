"""External API integration status, OAuth flows, tests, and live reads."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from backend.security import require_auth
from database.db import get_db
from integrations.cloudflare_client import fetch_cloudflare_zones
from integrations.google_suite import (
    exchange_google_code,
    fetch_recent_emails,
    fetch_search_console_sites,
    fetch_todays_meetings,
    fetch_youtube_stats,
    get_google_oauth_url,
    test_google_connection,
)
from integrations.linkedin_client import (
    exchange_linkedin_code,
    fetch_linkedin_profile,
    get_linkedin_oauth_url,
)
from integrations.meta_client import fetch_meta_overview
from integrations.shopify_client import fetch_shopify_products, fetch_shopify_store_summary
from integrations.stocks_weather_client import fetch_stock_quote, fetch_weather
from integrations.whatsapp_client import test_whatsapp_connection
from integrations.wordpress_client import fetch_wordpress_summary
from services.gemini_service import test_gemini_chat_connection
from services.settings_service import disconnect_integration, sync_integration_statuses
from services.voice_service import validate_voice_config

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


@router.get("/status", dependencies=[Depends(require_auth)])
def get_integrations_status(db: Session = Depends(get_db)) -> dict:
    return {"integrations": sync_integration_statuses(db)}


@router.post("/{name}/test", dependencies=[Depends(require_auth)])
async def test_integration(name: str, db: Session = Depends(get_db)) -> dict:
    if name == "gemini_chat":
        return test_gemini_chat_connection(db)
    if name == "gemini_voice":
        return validate_voice_config(db)
    if name == "google":
        return await test_google_connection(db)
    if name == "shopify_panel_craft":
        return await fetch_shopify_store_summary(db, "panel_craft")
    if name == "shopify_marblous":
        return await fetch_shopify_store_summary(db, "marblous")
    if name == "meta":
        return await fetch_meta_overview(db)
    if name == "linkedin":
        return await fetch_linkedin_profile(db)
    if name == "cloudflare":
        return await fetch_cloudflare_zones(db)
    if name == "wordpress":
        return await fetch_wordpress_summary(db)
    if name == "whatsapp":
        return await test_whatsapp_connection(db)
    if name == "stocks":
        return await fetch_stock_quote(db, "AAPL")
    if name == "weather":
        return await fetch_weather(db)
    raise HTTPException(status_code=404, detail=f"Unknown integration: {name}")


@router.post("/{name}/disconnect", dependencies=[Depends(require_auth)])
def disconnect(name: str, db: Session = Depends(get_db)) -> dict:
    ok = disconnect_integration(db, name)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Unknown integration: {name}")
    return {"ok": True, "integrations": sync_integration_statuses(db)}


# --- Google OAuth & Reads ---
@router.get("/google/auth-url", dependencies=[Depends(require_auth)])
def google_auth_url(db: Session = Depends(get_db)) -> dict:
    return get_google_oauth_url(db)


@router.get("/google/callback", response_class=HTMLResponse)
async def google_callback(code: str = "", error: str = "", db: Session = Depends(get_db)) -> str:
    if error or not code:
        return f"<html><body><h3>Google OAuth Failed</h3><p>{error or 'No code returned.'}</p></body></html>"
    res = await exchange_google_code(db, code)
    if res.get("ok"):
        return "<html><body><h3>ULTRON: Google Connected!</h3><p>You can close this window and return to ULTRON Settings.</p></body></html>"
    return f"<html><body><h3>Google OAuth Error</h3><pre>{res}</pre></body></html>"


@router.get("/google/emails", dependencies=[Depends(require_auth)])
async def google_emails(db: Session = Depends(get_db)) -> dict:
    return await fetch_recent_emails(db)


@router.get("/google/meetings", dependencies=[Depends(require_auth)])
async def google_meetings(db: Session = Depends(get_db)) -> dict:
    return await fetch_todays_meetings(db)


@router.get("/google/youtube", dependencies=[Depends(require_auth)])
async def google_youtube(db: Session = Depends(get_db)) -> dict:
    return await fetch_youtube_stats(db)


@router.get("/google/search-console", dependencies=[Depends(require_auth)])
async def google_gsc(db: Session = Depends(get_db)) -> dict:
    return await fetch_search_console_sites(db)


# --- LinkedIn OAuth ---
@router.get("/linkedin/auth-url", dependencies=[Depends(require_auth)])
def linkedin_auth_url(db: Session = Depends(get_db)) -> dict:
    return get_linkedin_oauth_url(db)


@router.get("/linkedin/callback", response_class=HTMLResponse)
async def linkedin_callback(code: str = "", error: str = "", db: Session = Depends(get_db)) -> str:
    if error or not code:
        return f"<html><body><h3>LinkedIn OAuth Failed</h3><p>{error or 'No code'}</p></body></html>"
    res = await exchange_linkedin_code(db, code)
    if res.get("ok"):
        return "<html><body><h3>ULTRON: LinkedIn Connected!</h3><p>You can close this tab.</p></body></html>"
    return f"<html><body><h3>LinkedIn Error</h3><pre>{res}</pre></body></html>"


# --- Shopify Dual Stores ---
@router.get("/shopify/{store_key}/summary", dependencies=[Depends(require_auth)])
async def shopify_summary(store_key: str, db: Session = Depends(get_db)) -> dict:
    return await fetch_shopify_store_summary(db, store_key=store_key)


@router.get("/shopify/{store_key}/products", dependencies=[Depends(require_auth)])
async def shopify_products(store_key: str, db: Session = Depends(get_db)) -> dict:
    return await fetch_shopify_products(db, store_key=store_key)


# --- Meta, WordPress, Cloudflare, Stocks, Weather ---
@router.get("/meta/overview", dependencies=[Depends(require_auth)])
async def meta_overview(db: Session = Depends(get_db)) -> dict:
    return await fetch_meta_overview(db)


@router.get("/wordpress/summary", dependencies=[Depends(require_auth)])
async def wp_summary(db: Session = Depends(get_db)) -> dict:
    return await fetch_wordpress_summary(db)


@router.get("/cloudflare/zones", dependencies=[Depends(require_auth)])
async def cf_zones(db: Session = Depends(get_db)) -> dict:
    return await fetch_cloudflare_zones(db)


@router.get("/stocks/{symbol}", dependencies=[Depends(require_auth)])
async def stock_quote(symbol: str, db: Session = Depends(get_db)) -> dict:
    return await fetch_stock_quote(db, symbol=symbol)


@router.get("/weather", dependencies=[Depends(require_auth)])
async def weather_info(city: str | None = None, db: Session = Depends(get_db)) -> dict:
    return await fetch_weather(db, city=city)
