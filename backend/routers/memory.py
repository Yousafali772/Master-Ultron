"""Memory management endpoints (DB + memory.json)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.security import require_auth
from database.db import get_db
from models.schemas import MemoryCreate, MemoryUpdate
from services.memory_service import add_memory, delete_memory, list_memories, update_memory

router = APIRouter(prefix="/api/memory", tags=["memory"], dependencies=[Depends(require_auth)])


@router.get("")
def get_memories(category: str | None = None, q: str | None = None, db: Session = Depends(get_db)) -> dict:
    return {"memories": list_memories(db, category=category, query=q)}


@router.post("")
def create_memory(payload: MemoryCreate, db: Session = Depends(get_db)) -> dict:
    try:
        mem = add_memory(
            db,
            content=payload.content,
            category=payload.category,
            source=payload.source,
            is_sensitive=payload.is_sensitive,
        )
        return {"ok": True, "memory": mem}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/{memory_id}")
def edit_memory(memory_id: int, payload: MemoryUpdate, db: Session = Depends(get_db)) -> dict:
    try:
        updated = update_memory(
            db,
            memory_id=memory_id,
            content=payload.content,
            category=payload.category,
            is_sensitive=payload.is_sensitive,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not updated:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"ok": True, "memory": updated}


@router.delete("/{memory_id}")
def remove_memory(memory_id: int, db: Session = Depends(get_db)) -> dict:
    if not delete_memory(db, memory_id):
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"ok": True}
