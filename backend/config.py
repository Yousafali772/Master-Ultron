"""Central configuration and environment loader for ULTRON."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)

LOCAL_KEYS_FILE = BASE_DIR / ".ultron_local_keys.json"


def _load_or_create_local_keys() -> dict[str, str]:
    """Ensure local secret/encryption keys exist across restarts when omitted from .env."""
    if LOCAL_KEYS_FILE.exists():
        try:
            data = json.loads(LOCAL_KEYS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("APP_SECRET_KEY") and data.get("ENCRYPTION_KEY"):
                return data
        except Exception:
            pass
    data = {
        "APP_SECRET_KEY": secrets.token_urlsafe(48),
        "ENCRYPTION_KEY": Fernet.generate_key().decode("utf-8"),
    }
    try:
        LOCAL_KEYS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass
    return data


_FALLBACK_KEYS = _load_or_create_local_keys()


def get_env(key: str, default: str = "") -> str:
    val = os.getenv(key)
    if val is None or val == "":
        return default
    return val


def get_secret_key() -> str:
    return get_env("APP_SECRET_KEY") or _FALLBACK_KEYS["APP_SECRET_KEY"]


def get_encryption_key() -> str:
    key = get_env("ENCRYPTION_KEY")
    if key:
        return key
    return _FALLBACK_KEYS["ENCRYPTION_KEY"]


class AppPaths:
    base_dir: Path = BASE_DIR
    tasks_file: Path = BASE_DIR / get_env("TASKS_FILE", "tasks.md")
    memory_file: Path = BASE_DIR / get_env("MEMORY_FILE", "memory.json")
    uploads_dir: Path = BASE_DIR / "uploads"
    static_dir: Path = BASE_DIR / "static"
    frontend_dist_dir: Path = BASE_DIR / "frontend" / "dist"


PATHS = AppPaths()
PATHS.uploads_dir.mkdir(parents=True, exist_ok=True)
PATHS.static_dir.mkdir(parents=True, exist_ok=True)


# Metadata for all configurable settings (secrets vs editable config)
SETTINGS_SCHEMA: list[dict[str, Any]] = [
    # Gemini Chat
    {"key": "GEMINI_API_KEY", "category": "gemini_chat", "is_secret": True, "label": "Gemini Chat API Key"},
    {"key": "GEMINI_MODEL", "category": "gemini_chat", "is_secret": False, "label": "Gemini Chat Model", "default": "gemini-4-hydrogen"},
    # Gemini Voice TTS
    {"key": "GEMINI_TTS_API_KEY", "category": "gemini_voice", "is_secret": True, "label": "Gemini TTS API Key"},
    {"key": "GEMINI_TTS_MODEL", "category": "gemini_voice", "is_secret": False, "label": "Gemini TTS Model", "default": "gemini-3.8-flash-tts"},
    {"key": "GEMINI_TTS_VOICE_NAME", "category": "gemini_voice", "is_secret": False, "label": "TTS Voice Name", "default": "Charon"},
    {"key": "GEMINI_TTS_VOICE_ID", "category": "gemini_voice", "is_secret": False, "label": "TTS Custom Voice ID", "default": ""},
    # Gemini Speech Recognition STT
    {"key": "GEMINI_STT_API_KEY", "category": "gemini_voice", "is_secret": True, "label": "Gemini STT API Key"},
    {"key": "GEMINI_STT_MODEL", "category": "gemini_voice", "is_secret": False, "label": "Gemini STT Model", "default": "gemini-3.5-transcribe"},
    # Google Suite
    {"key": "GOOGLE_CLIENT_ID", "category": "google", "is_secret": False, "label": "Google OAuth Client ID"},
    {"key": "GOOGLE_CLIENT_SECRET", "category": "google", "is_secret": True, "label": "Google OAuth Client Secret"},
    {"key": "GOOGLE_REDIRECT_URI", "category": "google", "is_secret": False, "label": "Google OAuth Redirect URI"},
    {"key": "GOOGLE_ACCESS_TOKEN", "category": "google", "is_secret": True, "label": "Google OAuth Access Token"},
    {"key": "GOOGLE_REFRESH_TOKEN", "category": "google", "is_secret": True, "label": "Google OAuth Refresh Token"},
    {"key": "YOUTUBE_API_KEY", "category": "google", "is_secret": True, "label": "YouTube Data API Key"},
    {"key": "YOUTUBE_CHANNEL_ID", "category": "google", "is_secret": False, "label": "YouTube Channel ID"},
    {"key": "GOOGLE_ANALYTICS_PROPERTY_ID", "category": "google", "is_secret": False, "label": "GA4 Property ID"},
    {"key": "SEARCH_CONSOLE_SITE_URL", "category": "google", "is_secret": False, "label": "Search Console Site URL"},
    # Shopify - The Panel Craft
    {"key": "SHOPIFY_PANEL_CRAFT_DOMAIN", "category": "shopify_panel_craft", "is_secret": False, "label": "The Panel Craft Domain"},
    {"key": "SHOPIFY_PANEL_CRAFT_ACCESS_TOKEN", "category": "shopify_panel_craft", "is_secret": True, "label": "The Panel Craft Admin Token"},
    # Shopify - Marblous
    {"key": "SHOPIFY_MARBLOUS_DOMAIN", "category": "shopify_marblous", "is_secret": False, "label": "Marblous Domain"},
    {"key": "SHOPIFY_MARBLOUS_ACCESS_TOKEN", "category": "shopify_marblous", "is_secret": True, "label": "Marblous Admin Token"},
    # Meta
    {"key": "META_APP_ID", "category": "meta", "is_secret": False, "label": "Meta App ID"},
    {"key": "META_APP_SECRET", "category": "meta", "is_secret": True, "label": "Meta App Secret"},
    {"key": "META_ACCESS_TOKEN", "category": "meta", "is_secret": True, "label": "Meta Access Token"},
    {"key": "META_PAGE_ID", "category": "meta", "is_secret": False, "label": "Facebook Page ID"},
    {"key": "META_AD_ACCOUNT_ID", "category": "meta", "is_secret": False, "label": "Meta Ad Account ID"},
    # LinkedIn
    {"key": "LINKEDIN_CLIENT_ID", "category": "linkedin", "is_secret": False, "label": "LinkedIn Client ID"},
    {"key": "LINKEDIN_CLIENT_SECRET", "category": "linkedin", "is_secret": True, "label": "LinkedIn Client Secret"},
    {"key": "LINKEDIN_ACCESS_TOKEN", "category": "linkedin", "is_secret": True, "label": "LinkedIn Access Token"},
    {"key": "LINKEDIN_REDIRECT_URI", "category": "linkedin", "is_secret": False, "label": "LinkedIn Redirect URI"},
    # Cloudflare
    {"key": "CLOUDFLARE_API_TOKEN", "category": "cloudflare", "is_secret": True, "label": "Cloudflare API Token"},
    {"key": "CLOUDFLARE_ACCOUNT_ID", "category": "cloudflare", "is_secret": False, "label": "Cloudflare Account ID"},
    # WordPress
    {"key": "WORDPRESS_SITE_URL", "category": "wordpress", "is_secret": False, "label": "WordPress Site URL"},
    {"key": "WORDPRESS_USERNAME", "category": "wordpress", "is_secret": False, "label": "WordPress Username"},
    {"key": "WORDPRESS_APPLICATION_PASSWORD", "category": "wordpress", "is_secret": True, "label": "WordPress App Password"},
    # Dropshipping
    {"key": "HHC_API_URL", "category": "dropshipping", "is_secret": False, "label": "HHC Supplier API URL"},
    {"key": "HHC_API_KEY", "category": "dropshipping", "is_secret": True, "label": "HHC Supplier API Key"},
    {"key": "AR_API_URL", "category": "dropshipping", "is_secret": False, "label": "AR Dropshipping API URL"},
    {"key": "AR_API_KEY", "category": "dropshipping", "is_secret": True, "label": "AR Dropshipping API Key"},
    # WhatsApp
    {"key": "WHATSAPP_PHONE_NUMBER_ID", "category": "whatsapp", "is_secret": False, "label": "WhatsApp Phone Number ID"},
    {"key": "WHATSAPP_ACCESS_TOKEN", "category": "whatsapp", "is_secret": True, "label": "WhatsApp Access Token"},
    # Stocks & Weather
    {"key": "STOCKS_API_KEY", "category": "stocks", "is_secret": True, "label": "Stocks API Key"},
    {"key": "STOCKS_API_BASE_URL", "category": "stocks", "is_secret": False, "label": "Stocks API Base URL", "default": "https://www.alphavantage.co/query"},
    {"key": "WEATHER_API_KEY", "category": "weather", "is_secret": True, "label": "Weather API Key"},
    {"key": "WEATHER_DEFAULT_CITY", "category": "weather", "is_secret": False, "label": "Default Weather City", "default": "Lahore"},
    # Monitoring Schedules
    {"key": "MONITOR_INTERVAL_MINUTES", "category": "monitoring", "is_secret": False, "label": "Monitoring Interval (mins)", "default": "15"},
    {"key": "DAILY_BRIEFING_HOUR", "category": "monitoring", "is_secret": False, "label": "Daily Briefing Hour (0-23)", "default": "8"},
]

SETTINGS_BY_KEY = {item["key"]: item for item in SETTINGS_SCHEMA}
