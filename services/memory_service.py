"""Persistent memory service backed by database + memory.json synchronization."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.config import PATHS
from database.db import MemoryEntry

_SENSITIVE_PATTERNS = [
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z\-_]{16,}\b"),
    re.compile(r"\bshpat_[0-9A-Za-z]{16,}\b"),
    re.compile(r"\bpassword\s*[:=]\s*\S+", re.IGNORECASE),
]

_YAAD_RAKHNA_RE = re.compile(
    r"^(?:hey\s+ultron[,\s]+)?(?:yaad\s+rakhna(?:\s+ke)?|remember(?:\s+that)?)\s*[:,-]?\s*(.+)$",
    re.IGNORECASE,
)


def contains_sensitive_secret(text: str) -> bool:
    return any(p.search(text) for p in _SENSITIVE_PATTERNS)


def extract_memory_command(text: str) -> Optional[str]:
    match = _YAAD_RAKHNA_RE.match(text.strip())
    if match:
        return match.group(1).strip()
    return None


def _sync_json_file(db: Session, memory_path: Optional[Path] = None) -> None:
    target = memory_path or PATHS.memory_file
    rows = (
        db.query(MemoryEntry)
        .filter(MemoryEntry.is_sensitive == False)  # noqa: E712
        .order_by(MemoryEntry.id.asc())
        .all()
    )
    payload = {
        "memories": [
            {
                "id": r.id,
                "content": r.content,
                "category": r.category,
                "source": r.source,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def bootstrap_memories_from_json(db: Session, memory_path: Optional[Path] = None) -> None:
    target = memory_path or PATHS.memory_file
    if not target.exists():
        _sync_json_file(db, target)
        return
    if db.query(MemoryEntry).count() > 0:
        return
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        for item in data.get("memories", []):
            content = str(item.get("content", "")).strip()
            if content and not contains_sensitive_secret(content):
                db.add(
                    MemoryEntry(
                        content=content,
                        category=str(item.get("category", "general")),
                        source=str(item.get("source", "json_import")),
                        is_sensitive=False,
                    )
                )
        db.commit()
    except Exception:
        pass


def list_memories(db: Session, category: Optional[str] = None, query: Optional[str] = None) -> list[dict[str, Any]]:
    q = db.query(MemoryEntry)
    if category:
        q = q.filter(MemoryEntry.category == category)
    if query:
        q = q.filter(MemoryEntry.content.ilike(f"%{query}%"))
    rows = q.order_by(MemoryEntry.updated_at.desc()).all()
    return [
        {
            "id": r.id,
            "content": r.content,
            "category": r.category,
            "source": r.source,
            "is_sensitive": r.is_sensitive,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]


def add_memory(
    db: Session,
    content: str,
    category: str = "general",
    source: str = "manual",
    is_sensitive: bool = False,
    allow_sensitive: bool = False,
) -> dict[str, Any]:
    if contains_sensitive_secret(content) and not allow_sensitive:
        raise ValueError(
            "Sensitive credentials or tokens cannot be saved in plain memory without explicit authorization."
        )
    entry = MemoryEntry(
        content=content.strip(),
        category=category.strip() or "general",
        source=source,
        is_sensitive=is_sensitive,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    _sync_json_file(db)
    return {
        "id": entry.id,
        "content": entry.content,
        "category": entry.category,
        "source": entry.source,
        "is_sensitive": entry.is_sensitive,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


def update_memory(
    db: Session,
    memory_id: int,
    content: Optional[str] = None,
    category: Optional[str] = None,
    is_sensitive: Optional[bool] = None,
) -> Optional[dict[str, Any]]:
    entry = db.query(MemoryEntry).filter(MemoryEntry.id == memory_id).first()
    if not entry:
        return None
    if content is not None:
        if contains_sensitive_secret(content):
            raise ValueError("Cannot store raw API keys or passwords in memory.")
        entry.content = content.strip()
    if category is not None:
        entry.category = category.strip()
    if is_sensitive is not None:
        entry.is_sensitive = is_sensitive
    db.commit()
    db.refresh(entry)
    _sync_json_file(db)
    return {
        "id": entry.id,
        "content": entry.content,
        "category": entry.category,
        "source": entry.source,
        "is_sensitive": entry.is_sensitive,
    }


def delete_memory(db: Session, memory_id: int) -> bool:
    entry = db.query(MemoryEntry).filter(MemoryEntry.id == memory_id).first()
    if not entry:
        return False
    db.delete(entry)
    db.commit()
    _sync_json_file(db)
    return True


def relevant_memories_context(db: Session, user_message: str, limit: int = 8) -> list[str]:
    rows = db.query(MemoryEntry).filter(MemoryEntry.is_sensitive == False).order_by(MemoryEntry.updated_at.desc()).all()  # noqa: E712
    if not rows:
        return []
    words = {w.lower() for w in re.findall(r"[a-zA-Z0-9_]{3,}", user_message)}
    scored: list[tuple[int, MemoryEntry]] = []
    for r in rows:
        mem_words = set(re.findall(r"[a-zA-Z0-9_]{3,}", r.content.lower()))
        overlap = len(words & mem_words)
        scored.append((overlap, r))
    scored.sort(key=lambda item: (item[0], item[1].id), reverse=True)
    return [f"[{r.category}] {r.content}" for _, r in scored[:limit]]
