"""Chat, coding assistant, and conversation history endpoints."""

from __future__ import annotations

import base64

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.security import check_rate_limit, require_auth
from database.db import ConversationMessage, get_db
from models.schemas import ChatRequest, CodingAssistRequest
from services.gemini_service import chat_with_ultron
from services.voice_service import synthesize_speech

router = APIRouter(prefix="/api/chat", tags=["chat"], dependencies=[Depends(require_auth), Depends(check_rate_limit)])


@router.post("")
def send_chat(payload: ChatRequest, db: Session = Depends(get_db)) -> dict:
    result = chat_with_ultron(db, payload.message, session_id=payload.session_id)
    if payload.speak and result.get("reply"):
        tts = synthesize_speech(db, result["reply"])
        if tts.get("ok"):
            result["audio_base64"] = base64.b64encode(tts["audio_bytes"]).decode("ascii")
            result["audio_mime_type"] = tts["mime_type"]
        else:
            result["tts_error"] = tts.get("error")
    return result


@router.get("/history")
def get_history(session_id: str = "default", limit: int = 50, db: Session = Depends(get_db)) -> dict:
    rows = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.session_id == session_id)
        .order_by(ConversationMessage.id.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return {
        "session_id": session_id,
        "messages": [
            {
                "id": r.id,
                "role": r.role,
                "content": r.content,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.delete("/history")
def clear_history(session_id: str = "default", db: Session = Depends(get_db)) -> dict:
    db.query(ConversationMessage).filter(ConversationMessage.session_id == session_id).delete()
    db.commit()
    return {"ok": True}


@router.post("/coding")
def coding_assistant(payload: CodingAssistRequest, db: Session = Depends(get_db)) -> dict:
    composed = (
        f"[CODING & WEB DEV REQUEST | Platform: {payload.platform}]\n"
        f"Task: {payload.prompt}\n"
    )
    if payload.existing_code.strip():
        composed += f"\nExisting Code:\n```\n{payload.existing_code}\n```\n"
    composed += (
        "\nRemember: Provide clean, production-ready code and explain any live deployment or theme edits "
        "that require Boss approval before applying."
    )
    return chat_with_ultron(db, composed, session_id="coding")
