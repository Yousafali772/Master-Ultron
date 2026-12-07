"""Task management endpoints directly linked to tasks.md."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.security import require_auth
from models.schemas import TaskCreate, TaskUpdate
from services.tasks_service import tasks_service

router = APIRouter(prefix="/api/tasks", tags=["tasks"], dependencies=[Depends(require_auth)])


@router.get("")
def list_tasks(category: str | None = None, completed: bool | None = None) -> dict:
    return tasks_service.list_tasks(category=category, completed=completed)


@router.get("/raw")
def raw_markdown() -> dict:
    return {"content": tasks_service.get_raw_markdown(), "path": str(tasks_service.tasks_path)}


@router.post("/reload")
def reload_tasks() -> dict:
    tasks_service.reload_if_changed(force=True)
    return tasks_service.list_tasks()


@router.post("")
def create_task(payload: TaskCreate) -> dict:
    created = tasks_service.add_task(
        title=payload.title,
        category=payload.category,
        priority=payload.priority,
        due_date=payload.due_date or "",
    )
    return {"ok": True, "task": created}


@router.patch("/{task_id}")
def update_task(task_id: str, payload: TaskUpdate) -> dict:
    updated = tasks_service.update_task(
        task_id=task_id,
        title=payload.title,
        priority=payload.priority,
        due_date=payload.due_date,
        completed=payload.completed,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found in tasks.md")
    return {"ok": True, "task": updated}


@router.delete("/{task_id}")
def remove_task(task_id: str) -> dict:
    ok = tasks_service.delete_task(task_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Task not found in tasks.md")
    return {"ok": True}
