"""Dynamic configuration service with encrypted database overrides and .env fallback."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.config import SETTINGS_BY_KEY, SETTINGS_SCHEMA, get_env
from backend.security import decrypt_value, encrypt_value, mask_secret
from database.db import ConfigSetting, IntegrationStatus

INTEGRATION_DEFINITIONS: list[dict[str, Any]] = [
    {"name": "gemini_chat", "display_name": "Gemini Chat Brain", "required_keys": ["GEMINI_API_KEY"]},
    {"name": "gemini_voice", "display_name": "Gemini Voice (TTS / STT)", "required_keys": ["GEMINI_TTS_API_KEY"]},
    {"name": "google", "display_name": "Google Suite (Gmail/Calendar/YouTube/GSC/GA4)", "required_keys": ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"]},
    {"name": "shopify_panel_craft", "display_name": "Shopify – The Panel Craft", "required_keys": ["SHOPIFY_PANEL_CRAFT_DOMAIN", "SHOPIFY_PANEL_CRAFT_ACCESS_TOKEN"]},
    {"name": "shopify_marblous", "display_name": "Shopify – Marblous", "required_keys": ["SHOPIFY_MARBLOUS_DOMAIN", "SHOPIFY_MARBLOUS_ACCESS_TOKEN"]},
    {"name": "meta", "display_name": "Meta Graph & Marketing API", "required_keys": ["META_ACCESS_TOKEN"]},
    {"name": "linkedin", "display_name": "LinkedIn API", "required_keys": ["LINKEDIN_ACCESS_TOKEN"]},
    {"name": "cloudflare", "display_name": "Cloudflare API", "required_keys": ["CLOUDFLARE_API_TOKEN"]},
    {"name": "wordpress", "display_name": "WordPress REST API", "required_keys": ["WORDPRESS_SITE_URL", "WORDPRESS_USERNAME", "WORDPRESS_APPLICATION_PASSWORD"]},
    {"name": "dropshipping", "display_name": "Pakistan Dropshipping (HHC & AR)", "required_keys": ["HHC_API_URL"]},
    {"name": "whatsapp", "display_name": "WhatsApp Cloud API", "required_keys": ["WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_ACCESS_TOKEN"]},
    {"name": "stocks", "display_name": "Stock Market API", "required_keys": ["STOCKS_API_KEY"]},
    {"name": "weather", "display_name": "Weather API", "required_keys": ["WEATHER_API_KEY"]},
]


def get_setting(db: Session, key: str, default: str = "") -> str:
    row = db.query(ConfigSetting).filter(ConfigSetting.key == key).first()
    if row is not None:
        val = decrypt_value(row.encrypted_value) if row.is_secret else row.encrypted_value
        if val:
            return val
    env_val = get_env(key)
    if env_val:
        return env_val
    schema = SETTINGS_BY_KEY.get(key, {})
    return str(schema.get("default", default))


def get_voice_config(db: Session) -> dict[str, str]:
    chat_key = get_setting(db, "GEMINI_API_KEY")
    tts_key = get_setting(db, "GEMINI_TTS_API_KEY") or chat_key
    stt_key = get_setting(db, "GEMINI_STT_API_KEY") or tts_key or chat_key
    return {
        "chat_model": get_setting(db, "GEMINI_MODEL", "gemini-4-hydrogen"),
        "tts_model": get_setting(db, "GEMINI_TTS_MODEL", "gemini-3.8-flash-tts"),
        "tts_voice_name": get_setting(db, "GEMINI_TTS_VOICE_NAME", "Charon"),
        "tts_voice_id": get_setting(db, "GEMINI_TTS_VOICE_ID", ""),
        "stt_model": get_setting(db, "GEMINI_STT_MODEL", "gemini-3.5-transcribe"),
        "has_chat_key": str(bool(chat_key)),
        "has_tts_key": str(bool(tts_key)),
        "has_stt_key": str(bool(stt_key)),
        "shared_key_fallback": str(not bool(get_setting(db, "GEMINI_TTS_API_KEY")) and bool(chat_key)),
    }


def get_masked_settings(db: Session) -> list[dict[str, Any]]:
    db_rows = {r.key: r for r in db.query(ConfigSetting).all()}
    result: list[dict[str, Any]] = []
    for item in SETTINGS_SCHEMA:
        key = item["key"]
        is_secret = bool(item["is_secret"])
        row = db_rows.get(key)
        raw_val = ""
        source = "default"
        if row is not None:
            raw_val = decrypt_value(row.encrypted_value) if is_secret else row.encrypted_value
            if raw_val:
                source = "dashboard"
        if not raw_val:
            env_val = os.getenv(key, "")
            if env_val:
                raw_val = env_val
                source = "env"
        if not raw_val and "default" in item:
            raw_val = str(item["default"])

        result.append(
            {
                "key": key,
                "label": item["label"],
                "category": item["category"],
                "is_secret": is_secret,
                "has_value": bool(raw_val),
                "value": mask_secret(raw_val) if is_secret else raw_val,
                "source": source,
            }
        )
    return result


def save_settings(db: Session, updates: dict[str, str]) -> dict[str, Any]:
    updated_keys: list[str] = []
    for key, value in updates.items():
        if key not in SETTINGS_BY_KEY:
            continue
        meta = SETTINGS_BY_KEY[key]
        is_secret = bool(meta["is_secret"])
        clean_val = (value or "").strip()

        # Ignore masked placeholder echoes like "AIz***123" from UI
        if is_secret and "*" in clean_val and clean_val == mask_secret(get_setting(db, key)):
            continue

        row = db.query(ConfigSetting).filter(ConfigSetting.key == key).first()
        stored_val = encrypt_value(clean_val) if (is_secret and clean_val) else clean_val
        if row is None:
            row = ConfigSetting(
                key=key,
                encrypted_value=stored_val,
                is_secret=is_secret,
                category=meta["category"],
            )
            db.add(row)
        else:
            row.encrypted_value = stored_val
            row.updated_at = datetime.now(timezone.utc)
        updated_keys.append(key)

    db.commit()
    sync_integration_statuses(db)
    return {"updated": updated_keys}


def sync_integration_statuses(db: Session) -> list[dict[str, Any]]:
    statuses: list[dict[str, Any]] = []
    for defn in INTEGRATION_DEFINITIONS:
        name = defn["name"]
        row = db.query(IntegrationStatus).filter(IntegrationStatus.name == name).first()
        if row is None:
            row = IntegrationStatus(name=name, display_name=defn["display_name"], status="awaiting_config")
            db.add(row)

        if name == "gemini_voice":
            configured = bool(get_setting(db, "GEMINI_TTS_API_KEY") or get_setting(db, "GEMINI_API_KEY"))
        elif name == "dropshipping":
            configured = bool(
                (get_setting(db, "HHC_API_URL") and get_setting(db, "HHC_API_KEY"))
                or (get_setting(db, "AR_API_URL") and get_setting(db, "AR_API_KEY"))
            )
        elif name == "google":
            configured = bool(
                get_setting(db, "YOUTUBE_API_KEY")
                or (get_setting(db, "GOOGLE_CLIENT_ID") and get_setting(db, "GOOGLE_CLIENT_SECRET"))
            )
        else:
            configured = all(bool(get_setting(db, k)) for k in defn["required_keys"])

        if row.status == "disconnected" and not configured:
            pass
        elif configured and row.status in ("awaiting_config", "disconnected"):
            row.status = "configured"
        elif not configured and row.status not in ("disconnected", "error"):
            row.status = "awaiting_config"

        statuses.append(
            {
                "name": row.name,
                "display_name": row.display_name,
                "status": row.status,
                "configured": configured,
                "last_sync": row.last_sync.isoformat() if row.last_sync else None,
                "last_error": row.last_error,
            }
        )

    db.commit()
    return statuses


def set_integration_test_result(
    db: Session,
    name: str,
    ok: bool,
    error_message: Optional[str] = None,
) -> None:
    row = db.query(IntegrationStatus).filter(IntegrationStatus.name == name).first()
    if row is None:
        defn = next((d for d in INTEGRATION_DEFINITIONS if d["name"] == name), None)
        row = IntegrationStatus(
            name=name,
            display_name=defn["display_name"] if defn else name,
        )
        db.add(row)
    row.status = "connected" if ok else "error"
    row.last_sync = datetime.now(timezone.utc)
    row.last_error = None if ok else (error_message or "Connection test failed")
    db.commit()


def disconnect_integration(db: Session, name: str) -> bool:
    defn = next((d for d in INTEGRATION_DEFINITIONS if d["name"] == name), None)
    if not defn:
        return False
    keys_in_cat = [item["key"] for item in SETTINGS_SCHEMA if item["category"] == name and item["is_secret"]]
    for k in keys_in_cat:
        row = db.query(ConfigSetting).filter(ConfigSetting.key == k).first()
        if row:
            row.encrypted_value = ""
    status_row = db.query(IntegrationStatus).filter(IntegrationStatus.name == name).first()
    if status_row:
        status_row.status = "disconnected"
        status_row.last_error = None
    db.commit()
    return True
