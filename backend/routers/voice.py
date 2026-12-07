"""Voice endpoints: TTS synthesis, STT transcription, voice validation & catalog."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from backend.security import check_rate_limit, require_auth
from database.db import get_db
from models.schemas import TTSRequest
from services.settings_service import get_voice_config
from services.voice_service import (
    list_available_voices,
    synthesize_speech,
    transcribe_audio,
    validate_voice_config,
)

router = APIRouter(prefix="/api/voice", tags=["voice"], dependencies=[Depends(require_auth), Depends(check_rate_limit)])


@router.get("/config")
def voice_config(db: Session = Depends(get_db)) -> dict:
    return get_voice_config(db)


@router.get("/voices")
def available_voices(search: str = "", db: Session = Depends(get_db)) -> dict:
    return list_available_voices(db, search=search)


@router.post("/validate")
def validate_voice(
    voice_name: str | None = None,
    voice_id: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    return validate_voice_config(db, voice_name=voice_name, voice_id=voice_id)


@router.post("/tts")
def text_to_speech(payload: TTSRequest, db: Session = Depends(get_db)) -> Response:
    res = synthesize_speech(
        db,
        text=payload.text,
        style=payload.style or "calm, witty, confident, and helpful",
        voice_name=payload.voice_name,
        voice_id=payload.voice_id,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "TTS failed"))
    return Response(content=res["audio_bytes"], media_type=res.get("mime_type", "audio/wav"))


@router.post("/stt")
async def speech_to_text(file: UploadFile = File(...), db: Session = Depends(get_db)) -> dict:
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload")
    mime_type = file.content_type or "audio/webm"
    return transcribe_audio(db, audio_bytes=audio_bytes, mime_type=mime_type)
