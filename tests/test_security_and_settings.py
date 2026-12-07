"""Tests for security encryption, secret masking, settings persistence, and voice validation."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.security import create_access_token, decrypt_value, encrypt_value, mask_secret, verify_access_token
from database.db import Base
from services.settings_service import disconnect_integration, get_masked_settings, get_setting, save_settings
from services.voice_service import validate_voice_config


def test_encryption_and_jwt():
    cipher = encrypt_value("secret-shopify-token-123")
    assert cipher != "secret-shopify-token-123"
    assert decrypt_value(cipher) == "secret-shopify-token-123"
    assert mask_secret("AIzaSyABC123456789XYZ") != "AIzaSyABC123456789XYZ"
    assert mask_secret("AIzaSyABC123456789XYZ").startswith("AIz")

    tok = create_access_token("boss")
    payload = verify_access_token(tok)
    assert payload is not None
    assert payload["sub"] == "boss"


def test_settings_masking_and_voice_validation():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    save_settings(
        db,
        {
            "GEMINI_API_KEY": "AIzaTestKeyForUnitTests123456",
            "GEMINI_TTS_VOICE_NAME": "Kore",
            "GEMINI_TTS_VOICE_ID": "",
        },
    )
    assert get_setting(db, "GEMINI_API_KEY") == "AIzaTestKeyForUnitTests123456"

    masked = {s["key"]: s for s in get_masked_settings(db)}
    assert masked["GEMINI_API_KEY"]["has_value"] is True
    assert "AIzaTestKeyForUnitTests123456" not in masked["GEMINI_API_KEY"]["value"]
    assert masked["GEMINI_TTS_VOICE_NAME"]["value"] == "Kore"

    # Prebuilt voice validates cleanly when key is configured
    v = validate_voice_config(db)
    assert v["valid"] is True
    assert v["voice"] == "Kore"
    assert v["mode"] == "voice_name"

    assert disconnect_integration(db, "gemini_chat") is True
    assert get_setting(db, "GEMINI_API_KEY") == ""
    db.close()
