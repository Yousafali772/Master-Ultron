"""Gemini Voice Engine: separate TTS and STT credentials, voice validation, and audio I/O."""

from __future__ import annotations

import base64
from typing import Any, Optional

from google import genai
from sqlalchemy.orm import Session

from services.settings_service import get_setting, set_integration_test_result

PREBUILT_GEMINI_VOICES: list[dict[str, str]] = [
    {"name": "Charon", "tone": "Informative"},
    {"name": "Kore", "tone": "Firm"},
    {"name": "Puck", "tone": "Upbeat"},
    {"name": "Zephyr", "tone": "Bright"},
    {"name": "Fenrir", "tone": "Excitable"},
    {"name": "Leda", "tone": "Youthful"},
    {"name": "Orus", "tone": "Firm"},
    {"name": "Aoede", "tone": "Breezy"},
    {"name": "Callirrhoe", "tone": "Easy-going"},
    {"name": "Autonoe", "tone": "Bright"},
    {"name": "Enceladus", "tone": "Breathy"},
    {"name": "Iapetus", "tone": "Clear"},
    {"name": "Umbriel", "tone": "Easy-going"},
    {"name": "Algieba", "tone": "Smooth"},
    {"name": "Despina", "tone": "Smooth"},
    {"name": "Erinome", "tone": "Clear"},
    {"name": "Algenib", "tone": "Gravelly"},
    {"name": "Rasalgethi", "tone": "Informative"},
    {"name": "Laomedeia", "tone": "Upbeat"},
    {"name": "Achernar", "tone": "Soft"},
    {"name": "Alnilam", "tone": "Firm"},
    {"name": "Schedar", "tone": "Even"},
    {"name": "Gacrux", "tone": "Mature"},
    {"name": "Pulcherrima", "tone": "Forward"},
    {"name": "Achird", "tone": "Friendly"},
    {"name": "Zubenelgenubi", "tone": "Casual"},
    {"name": "Vindemiatrix", "tone": "Gentle"},
    {"name": "Sadachbia", "tone": "Lively"},
    {"name": "Sadaltager", "tone": "Knowledgeable"},
    {"name": "Sulafat", "tone": "Warm"},
]

PREBUILT_VOICE_NAMES = {v["name"].lower(): v["name"] for v in PREBUILT_GEMINI_VOICES}


def _resolve_tts_key(db: Session) -> tuple[str, bool]:
    dedicated = get_setting(db, "GEMINI_TTS_API_KEY")
    if dedicated:
        return dedicated, False
    return get_setting(db, "GEMINI_API_KEY"), True


def _resolve_stt_key(db: Session) -> tuple[str, bool]:
    dedicated = get_setting(db, "GEMINI_STT_API_KEY")
    if dedicated:
        return dedicated, False
    tts = get_setting(db, "GEMINI_TTS_API_KEY")
    if tts:
        return tts, True
    return get_setting(db, "GEMINI_API_KEY"), True


def _select_voice_target(
    db: Session,
    override_voice_name: Optional[str] = None,
    override_voice_id: Optional[str] = None,
) -> tuple[str, str]:
    """Return (target_voice_identifier, mode) without inventing an unsupported ID parameter."""
    voice_id = (override_voice_id if override_voice_id is not None else get_setting(db, "GEMINI_TTS_VOICE_ID")).strip()
    voice_name = (
        override_voice_name if override_voice_name is not None else get_setting(db, "GEMINI_TTS_VOICE_NAME", "Charon")
    ).strip()

    if voice_id:
        return voice_id, "voice_id"
    if voice_name:
        canonical = PREBUILT_VOICE_NAMES.get(voice_name.lower(), voice_name)
        return canonical, "voice_name"
    return "Charon", "voice_name"


def validate_voice_config(
    db: Session,
    voice_name: Optional[str] = None,
    voice_id: Optional[str] = None,
) -> dict[str, Any]:
    api_key, shared = _resolve_tts_key(db)
    target, mode = _select_voice_target(db, voice_name, voice_id)
    tts_model = get_setting(db, "GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")

    if not api_key:
        return {
            "valid": False,
            "status": "awaiting_config",
            "voice": target,
            "mode": mode,
            "model": tts_model,
            "error": "Neither GEMINI_TTS_API_KEY nor GEMINI_API_KEY is configured.",
        }

    if mode == "voice_name" and target.lower() in PREBUILT_VOICE_NAMES:
        return {
            "valid": True,
            "status": "valid_prebuilt",
            "voice": PREBUILT_VOICE_NAMES[target.lower()],
            "mode": mode,
            "model": tts_model,
            "shared_key": shared,
        }

    # Validate custom voice_id or Extended Voice Library voice_name against Gemini Voices API
    try:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        if mode == "voice_id":
            details = client.voices.get(id=target)
            return {
                "valid": True,
                "status": "valid_custom_id",
                "voice": details.id,
                "display_name": getattr(details, "display_name", details.id),
                "mode": mode,
                "model": tts_model,
                "shared_key": shared,
            }
        listed = client.voices.list(search=target, page_size=10)
        matched = next(
            (
                v
                for v in (listed.voices or [])
                if (getattr(v, "display_name", "") or "").lower() == target.lower() or v.id == target
            ),
            None,
        )
        if matched:
            return {
                "valid": True,
                "status": "valid_library_voice",
                "voice": matched.id or matched.display_name,
                "display_name": getattr(matched, "display_name", target),
                "mode": mode,
                "model": tts_model,
                "shared_key": shared,
            }
        return {
            "valid": False,
            "status": "invalid_voice",
            "voice": target,
            "mode": mode,
            "model": tts_model,
            "error": f"Voice '{target}' was not found in Prebuilt Voices or Extended Voice Library.",
        }
    except Exception as exc:
        return {
            "valid": False,
            "status": "validation_error",
            "voice": target,
            "mode": mode,
            "model": tts_model,
            "error": str(exc),
        }


def synthesize_speech(
    db: Session,
    text: str,
    style: str = "calm, witty, confident, and helpful",
    voice_name: Optional[str] = None,
    voice_id: Optional[str] = None,
) -> dict[str, Any]:
    validation = validate_voice_config(db, voice_name=voice_name, voice_id=voice_id)
    if not validation.get("valid"):
        return {"ok": False, "error": validation.get("error", "Voice configuration is invalid."), "validation": validation}

    api_key, _ = _resolve_tts_key(db)
    tts_model = get_setting(db, "GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    target_voice = validation["voice"]

    try:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        interaction = client.interactions.create(
            model=tts_model,
            input=[
                {
                    "type": "user_input",
                    "content": [
                        {
                            "type": "text",
                            "text": text,
                            "annotations": [{"type": "speech_metadata", "style": style}],
                        }
                    ],
                }
            ],
            response_format={"type": "audio"},
            generation_config={"speech_config": [{"voice": target_voice}]},
        )
        audio_obj = getattr(interaction, "output_audio", None)
        if not audio_obj or not getattr(audio_obj, "data", None):
            return {"ok": False, "error": "Gemini TTS returned no audio payload."}
        audio_bytes = base64.b64decode(audio_obj.data)
        set_integration_test_result(db, "gemini_voice", True)
        return {
            "ok": True,
            "audio_bytes": audio_bytes,
            "mime_type": getattr(audio_obj, "mime_type", None) or "audio/wav",
            "voice": target_voice,
            "model": tts_model,
        }
    except Exception as exc:
        set_integration_test_result(db, "gemini_voice", False, str(exc))
        return {"ok": False, "error": str(exc)}


def transcribe_audio(
    db: Session,
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
) -> dict[str, Any]:
    api_key, shared = _resolve_stt_key(db)
    if not api_key:
        return {
            "ok": False,
            "status": "awaiting_config",
            "error": "GEMINI_STT_API_KEY (or fallback GEMINI_API_KEY) is not configured.",
        }

    stt_model = get_setting(db, "GEMINI_STT_MODEL", "gemini-3.5-transcribe")
    encoded = base64.b64encode(audio_bytes).decode("ascii")
    try:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        response = client.interactions.create(
            model=stt_model,
            input=[{"type": "audio", "data": encoded, "mime_type": mime_type}],
            generation_config={"transcription_config": {"language_codes": []}},
        )
        transcript = (response.output_text or "").strip()
        set_integration_test_result(db, "gemini_voice", True)
        return {
            "ok": True,
            "transcript": transcript,
            "model": stt_model,
            "shared_key": shared,
        }
    except Exception as exc:
        set_integration_test_result(db, "gemini_voice", False, str(exc))
        return {"ok": False, "error": str(exc)}


def list_available_voices(db: Session, search: str = "") -> dict[str, Any]:
    api_key, _ = _resolve_tts_key(db)
    extended: list[dict[str, Any]] = []
    if api_key:
        try:
            client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
            resp = client.voices.list(search=search or None, page_size=30)
            for v in resp.voices or []:
                extended.append(
                    {
                        "id": getattr(v, "id", ""),
                        "display_name": getattr(v, "display_name", ""),
                        "type": getattr(v, "type", ""),
                        "language_code": getattr(v, "language_code", ""),
                        "accent": getattr(v, "accent", ""),
                        "gender": getattr(v, "gender", ""),
                    }
                )
        except Exception:
            pass
    return {"prebuilt": PREBUILT_GEMINI_VOICES, "library": extended}
