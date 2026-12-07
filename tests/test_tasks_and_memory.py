"""Tests for tasks.md Markdown-preserving manager and Memory service."""

from __future__ import annotations

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.db import Base
from services.memory_service import (
    add_memory,
    delete_memory,
    extract_memory_command,
    list_memories,
    update_memory,
)
from services.tasks_service import TasksService


def test_tasks_md_lifecycle_preserves_custom_markdown(tmp_path: Path):
    md_file = tmp_path / "tasks.md"
    svc = TasksService(tasks_path=md_file)
    assert svc.template_just_created is True
    assert md_file.exists()

    # Add a task under WebRyva Agency
    added = svc.add_task(
        title="Send WebRyva proposal",
        category="WebRyva Agency",
        priority="high",
        due_date="2026-12-20",
    )
    assert added["title"] == "Send WebRyva proposal"
    assert added["priority"] == "high"
    assert added["due_date"] == "2026-12-20"

    # Ensure custom header & comments stay intact
    raw = svc.get_raw_markdown()
    assert "# ULTRON Master Tasks" in raw
    assert "## Shopify – The Panel Craft" in raw

    # Update completion
    updated = svc.update_task(added["id"], completed=True)
    assert updated is not None
    assert updated["completed"] is True

    # External edit simulation triggers auto-reload
    md_file.write_text(raw + "\n## Custom Section\n- [ ] External task | priority: low\n", encoding="utf-8")
    listing = svc.list_tasks()
    titles = [t["title"] for t in listing["tasks"]]
    assert "External task" in titles

    # Delete task
    ext_task = next(t for t in listing["tasks"] if t["title"] == "External task")
    assert svc.delete_task(ext_task["id"]) is True
    assert "External task" not in svc.get_raw_markdown()


def test_memory_yaad_rakhna_and_secret_guard(tmp_path: Path):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    assert extract_memory_command("Yaad rakhna client call 5pm hai") == "client call 5pm hai"
    assert extract_memory_command("Hey Ultron, yaad rakhna: Marblous price 2500") == "Marblous price 2500"

    mem = add_memory(db, "WebRyva prefers dark cyan UI", category="preference")
    assert mem["id"] > 0

    updated = update_memory(db, mem["id"], content="WebRyva prefers futuristic cyan UI")
    assert updated["content"] == "WebRyva prefers futuristic cyan UI"
    assert len(list_memories(db, query="cyan")) == 1

    # Sensitive token should be rejected
    try:
        add_memory(db, "My key is AIzaSyD-1234567890abcdefghijklmno")
        assert False, "Expected ValueError for raw API key"
    except ValueError:
        pass

    assert delete_memory(db, mem["id"]) is True
    db.close()
