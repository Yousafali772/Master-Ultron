"""WhatsApp Cloud API & wa.me prefilled chat link generator."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, set_integration_test_result


def build_wa_me_link(phone: str, message: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    encoded_msg = quote(message or "")
    if digits:
        return f"https://wa.me/{digits}?text={encoded_msg}"
    return f"https://wa.me/?text={encoded_msg}"


async def send_whatsapp_message(db: Session, to_phone: str, message: str) -> dict[str, Any]:
    phone_id = get_setting(db, "WHATSAPP_PHONE_NUMBER_ID")
    token = get_setting(db, "WHATSAPP_ACCESS_TOKEN")
    if not phone_id or not token:
        return awaiting_config("WhatsApp Cloud API", ["WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_ACCESS_TOKEN"])

    digits = re.sub(r"\D", "", to_phone or "")
    url = f"https://graph.facebook.com/v21.0/{phone_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": digits,
        "type": "text",
        "text": {"body": message},
    }
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload)
    if resp.status_code not in (200, 201):
        set_integration_test_result(db, "whatsapp", False, resp.text[:250])
        return {"ok": False, "error": resp.text}
    set_integration_test_result(db, "whatsapp", True)
    return {"ok": True, "data": resp.json()}


async def test_whatsapp_connection(db: Session) -> dict[str, Any]:
    phone_id = get_setting(db, "WHATSAPP_PHONE_NUMBER_ID")
    token = get_setting(db, "WHATSAPP_ACCESS_TOKEN")
    if not phone_id or not token:
        return awaiting_config("WhatsApp Cloud API", ["WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_ACCESS_TOKEN"])
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"https://graph.facebook.com/v21.0/{phone_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
    ok = resp.status_code == 200
    set_integration_test_result(db, "whatsapp", ok, None if ok else resp.text[:250])
    return {"ok": ok, "details": resp.json() if ok else resp.text[:300]}
