"""Google Suite integration: OAuth, Gmail, Calendar, YouTube Data v3, Search Console, and GA4."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, save_settings, set_integration_test_result

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
]


def get_google_oauth_url(db: Session) -> dict[str, Any]:
    client_id = get_setting(db, "GOOGLE_CLIENT_ID")
    redirect_uri = get_setting(db, "GOOGLE_REDIRECT_URI", "http://localhost:8000/api/integrations/google/callback")
    if not client_id:
        return awaiting_config("Google OAuth", ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"])
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(GOOGLE_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
    }
    return {"ok": True, "auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"}


async def exchange_google_code(db: Session, code: str) -> dict[str, Any]:
    client_id = get_setting(db, "GOOGLE_CLIENT_ID")
    client_secret = get_setting(db, "GOOGLE_CLIENT_SECRET")
    redirect_uri = get_setting(db, "GOOGLE_REDIRECT_URI", "http://localhost:8000/api/integrations/google/callback")
    if not client_id or not client_secret:
        return awaiting_config("Google OAuth", ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"])

    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
    data = resp.json()
    if resp.status_code != 200:
        set_integration_test_result(db, "google", False, data.get("error_description", resp.text))
        return {"ok": False, "error": data}

    updates = {"GOOGLE_ACCESS_TOKEN": data.get("access_token", "")}
    if data.get("refresh_token"):
        updates["GOOGLE_REFRESH_TOKEN"] = data["refresh_token"]
    save_settings(db, updates)
    set_integration_test_result(db, "google", True)
    return {"ok": True, "message": "Google OAuth connected successfully."}


async def _get_valid_access_token(db: Session) -> str:
    token = get_setting(db, "GOOGLE_ACCESS_TOKEN")
    if token:
        return token
    refresh_token = get_setting(db, "GOOGLE_REFRESH_TOKEN")
    client_id = get_setting(db, "GOOGLE_CLIENT_ID")
    client_secret = get_setting(db, "GOOGLE_CLIENT_SECRET")
    if refresh_token and client_id and client_secret:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            if resp.status_code == 200:
                new_tok = resp.json().get("access_token", "")
                if new_tok:
                    save_settings(db, {"GOOGLE_ACCESS_TOKEN": new_tok})
                    return new_tok
    return ""


async def fetch_recent_emails(db: Session, max_results: int = 8) -> dict[str, Any]:
    token = await _get_valid_access_token(db)
    if not token:
        return awaiting_config("Gmail API", ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "Google OAuth Sign-In"])
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(
            f"https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults={max_results}",
            headers=headers,
        )
        if resp.status_code != 200:
            return {"ok": False, "status": "error", "error": resp.text}
        messages = resp.json().get("messages", [])
        results = []
        for msg in messages[:max_results]:
            m_resp = await client.get(
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{msg['id']}?format=metadata&metadataHeaders=Subject&metadataHeaders=From&metadataHeaders=Date",
                headers=headers,
            )
            if m_resp.status_code == 200:
                payload = m_resp.json()
                hdrs = {h["name"]: h["value"] for h in payload.get("payload", {}).get("headers", [])}
                results.append(
                    {
                        "id": msg["id"],
                        "snippet": payload.get("snippet", ""),
                        "subject": hdrs.get("Subject", "(No Subject)"),
                        "from": hdrs.get("From", ""),
                        "date": hdrs.get("Date", ""),
                    }
                )
        return {"ok": True, "emails": results}


async def send_gmail_message(db: Session, to: str, subject: str, body: str) -> dict[str, Any]:
    token = await _get_valid_access_token(db)
    if not token:
        return awaiting_config("Gmail API", ["Google OAuth Sign-In"])
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {token}"},
            json={"raw": raw},
        )
    if resp.status_code not in (200, 201):
        return {"ok": False, "error": resp.text}
    return {"ok": True, "data": resp.json()}


async def fetch_todays_meetings(db: Session) -> dict[str, Any]:
    token = await _get_valid_access_token(db)
    if not token:
        return awaiting_config("Google Calendar API", ["Google OAuth Sign-In"])
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    end = (now + timedelta(days=1)).replace(hour=23, minute=59, second=59, microsecond=0).isoformat()
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(
            "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            headers={"Authorization": f"Bearer {token}"},
            params={"timeMin": start, "timeMax": end, "singleEvents": "true", "orderBy": "startTime"},
        )
    if resp.status_code != 200:
        return {"ok": False, "error": resp.text}
    items = [
        {
            "id": ev.get("id"),
            "summary": ev.get("summary", "(Untitled)"),
            "start": ev.get("start", {}).get("dateTime") or ev.get("start", {}).get("date"),
            "end": ev.get("end", {}).get("dateTime") or ev.get("end", {}).get("date"),
            "hangoutLink": ev.get("hangoutLink", ""),
        }
        for ev in resp.json().get("items", [])
    ]
    return {"ok": True, "meetings": items}


async def fetch_youtube_stats(db: Session) -> dict[str, Any]:
    api_key = get_setting(db, "YOUTUBE_API_KEY")
    channel_id = get_setting(db, "YOUTUBE_CHANNEL_ID")
    if not api_key:
        return awaiting_config("YouTube Data API v3", ["YOUTUBE_API_KEY"])
    params: dict[str, str] = {"part": "snippet,statistics", "key": api_key}
    if channel_id:
        params["id"] = channel_id
    else:
        token = await _get_valid_access_token(db)
        if not token:
            return awaiting_config("YouTube Data API v3", ["YOUTUBE_CHANNEL_ID (or Google OAuth)"])
        params["mine"] = "true"
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get("https://www.googleapis.com/youtube/v3/channels", params=params)
    if resp.status_code != 200:
        return {"ok": False, "error": resp.text}
    items = resp.json().get("items", [])
    if not items:
        return {"ok": True, "channel": None, "message": "No matching YouTube channel found."}
    ch = items[0]
    return {
        "ok": True,
        "title": ch.get("snippet", {}).get("title"),
        "statistics": ch.get("statistics", {}),
    }


async def fetch_search_console_sites(db: Session) -> dict[str, Any]:
    token = await _get_valid_access_token(db)
    if not token:
        return awaiting_config("Google Search Console", ["Google OAuth Sign-In"])
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            "https://www.googleapis.com/webmasters/v3/sites",
            headers={"Authorization": f"Bearer {token}"},
        )
    if resp.status_code != 200:
        return {"ok": False, "error": resp.text}
    return {"ok": True, "sites": resp.json().get("siteEntry", [])}


async def test_google_connection(db: Session) -> dict[str, Any]:
    yt_key = get_setting(db, "YOUTUBE_API_KEY")
    token = await _get_valid_access_token(db)
    if token:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get("https://www.googleapis.com/oauth2/v3/userinfo", headers={"Authorization": f"Bearer {token}"})
        ok = r.status_code == 200
        set_integration_test_result(db, "google", ok, None if ok else r.text)
        return {"ok": ok, "mode": "oauth", "details": r.json() if ok else r.text}
    if yt_key:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get("https://www.googleapis.com/youtube/v3/i18nLanguages", params={"part": "snippet", "key": yt_key})
        ok = r.status_code == 200
        set_integration_test_result(db, "google", ok, None if ok else r.text)
        return {"ok": ok, "mode": "youtube_api_key"}
    return awaiting_config("Google Suite", ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "YOUTUBE_API_KEY"])
