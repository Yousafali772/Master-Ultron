"""Markdown-preserving task manager backed by tasks.md with automatic file reload."""

from __future__ import annotations

import hashlib
import re
import threading
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Optional

from backend.config import PATHS

BLANK_TASKS_TEMPLATE = """# ULTRON Master Tasks

> Add your personal and business tasks below. ULTRON reads and syncs this file automatically without overwriting your structure.
> Format: `- [ ] Task description | priority: high/medium/low | due: YYYY-MM-DD`

## WebRyva Agency

## Shopify – The Panel Craft

## Shopify – Marblous

## Pakistan Dropshipping (HHC & AR)

## Marketing & Social Media

## Website Development & SEO

## Finance & Accounts

## Personal Productivity
"""

_TASK_LINE_RE = re.compile(r"^(\s*[-*]\s+\[([ xX])\]\s+)(.+)$")
_PRIORITY_RE = re.compile(r"\|\s*priority:\s*(high|medium|low)\b", re.IGNORECASE)
_DUE_RE = re.compile(r"\|\s*due:\s*(\d{4}-\d{2}-\d{2})\b", re.IGNORECASE)


@dataclass
class TaskItem:
    id: str
    line_number: int
    category: str
    title: str
    completed: bool
    priority: str = "medium"
    due_date: str = ""
    raw_line: str = ""


class TasksService:
    """Thread-safe parser and editor for tasks.md that preserves user formatting."""

    def __init__(self, tasks_path: Optional[Path] = None) -> None:
        self.tasks_path = tasks_path or PATHS.tasks_file
        self._lock = threading.RLock()
        self._last_sig: tuple[int, int] = (0, 0)
        self._cached_tasks: list[TaskItem] = []
        self._cached_categories: list[str] = []
        self.template_just_created: bool = False
        self.ensure_file_exists()

    def ensure_file_exists(self) -> bool:
        with self._lock:
            if not self.tasks_path.exists():
                self.tasks_path.parent.mkdir(parents=True, exist_ok=True)
                self.tasks_path.write_text(BLANK_TASKS_TEMPLATE, encoding="utf-8")
                self.template_just_created = True
                return True
            return False

    def _make_id(self, line_num: int, title: str) -> str:
        digest = hashlib.sha1(f"{line_num}:{title}".encode("utf-8")).hexdigest()[:8]
        return f"t_{line_num}_{digest}"

    def _parse_file(self) -> None:
        self.ensure_file_exists()
        text = self.tasks_path.read_text(encoding="utf-8")
        lines = text.splitlines()
        current_category = "General"
        tasks: list[TaskItem] = []
        categories: list[str] = []

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("## "):
                current_category = stripped[3:].strip() or "General"
                if current_category not in categories:
                    categories.append(current_category)
                continue

            match = _TASK_LINE_RE.match(line)
            if not match:
                continue

            completed = match.group(2).lower() == "x"
            body = match.group(3).strip()

            priority = "medium"
            p_match = _PRIORITY_RE.search(body)
            if p_match:
                priority = p_match.group(1).lower()

            due_date = ""
            d_match = _DUE_RE.search(body)
            if d_match:
                due_date = d_match.group(1)

            clean_title = _PRIORITY_RE.sub("", body)
            clean_title = _DUE_RE.sub("", clean_title).strip(" |")

            if current_category not in categories:
                categories.append(current_category)

            tasks.append(
                TaskItem(
                    id=self._make_id(idx, clean_title),
                    line_number=idx,
                    category=current_category,
                    title=clean_title,
                    completed=completed,
                    priority=priority,
                    due_date=due_date,
                    raw_line=line,
                )
            )

        self._cached_tasks = tasks
        self._cached_categories = categories
        st = self.tasks_path.stat()
        self._last_sig = (st.st_mtime_ns, st.st_size)

    def reload_if_changed(self, force: bool = False) -> None:
        with self._lock:
            self.ensure_file_exists()
            st = self.tasks_path.stat()
            sig = (st.st_mtime_ns, st.st_size)
            if force or sig != self._last_sig or not self._cached_categories:
                self._parse_file()

    def list_tasks(
        self,
        category: Optional[str] = None,
        completed: Optional[bool] = None,
    ) -> dict[str, Any]:
        with self._lock:
            self.reload_if_changed()
            items = self._cached_tasks
            if category:
                items = [t for t in items if t.category.lower() == category.lower()]
            if completed is not None:
                items = [t for t in items if t.completed == completed]

            return {
                "tasks_file": str(self.tasks_path),
                "template_created": self.template_just_created,
                "categories": list(self._cached_categories),
                "total": len(self._cached_tasks),
                "pending_count": sum(1 for t in self._cached_tasks if not t.completed),
                "completed_count": sum(1 for t in self._cached_tasks if t.completed),
                "tasks": [asdict(t) for t in items],
            }

    def get_raw_markdown(self) -> str:
        with self._lock:
            self.ensure_file_exists()
            return self.tasks_path.read_text(encoding="utf-8")

    def _format_task_line(self, title: str, completed: bool, priority: str, due_date: str) -> str:
        mark = "x" if completed else " "
        parts = [f"- [{mark}] {title.strip()}"]
        if priority and priority in {"high", "medium", "low"}:
            parts.append(f"priority: {priority}")
        if due_date:
            parts.append(f"due: {due_date}")
        return " | ".join(parts)

    def add_task(
        self,
        title: str,
        category: str = "Personal Productivity",
        priority: str = "medium",
        due_date: str = "",
    ) -> dict[str, Any]:
        with self._lock:
            self.ensure_file_exists()
            text = self.tasks_path.read_text(encoding="utf-8")
            lines = text.splitlines()
            new_line = self._format_task_line(title, False, priority, due_date)

            target_header = f"## {category.strip()}"
            header_idx: Optional[int] = None
            for i, line in enumerate(lines):
                if line.strip().lower() == target_header.lower():
                    header_idx = i
                    break

            if header_idx is None:
                if lines and lines[-1].strip() != "":
                    lines.append("")
                lines.append(target_header)
                lines.append(new_line)
            else:
                insert_idx = header_idx + 1
                while insert_idx < len(lines) and not lines[insert_idx].strip().startswith("## "):
                    insert_idx += 1
                # Insert before trailing blank lines inside the section
                while insert_idx > header_idx + 1 and lines[insert_idx - 1].strip() == "":
                    insert_idx -= 1
                lines.insert(insert_idx, new_line)

            self.tasks_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.template_just_created = False
            self.reload_if_changed(force=True)
            created = next(
                (t for t in reversed(self._cached_tasks) if t.title == title.strip()),
                self._cached_tasks[-1] if self._cached_tasks else None,
            )
            return asdict(created) if created else {"title": title}

    def update_task(
        self,
        task_id: str,
        title: Optional[str] = None,
        priority: Optional[str] = None,
        due_date: Optional[str] = None,
        completed: Optional[bool] = None,
    ) -> Optional[dict[str, Any]]:
        with self._lock:
            self.reload_if_changed()
            target = next((t for t in self._cached_tasks if t.id == task_id), None)
            if not target:
                return None

            lines = self.tasks_path.read_text(encoding="utf-8").splitlines()
            idx = target.line_number - 1
            if idx < 0 or idx >= len(lines):
                return None

            new_title = title.strip() if title is not None else target.title
            new_completed = completed if completed is not None else target.completed
            new_priority = priority if priority is not None else target.priority
            new_due = due_date if due_date is not None else target.due_date

            lines[idx] = self._format_task_line(new_title, new_completed, new_priority, new_due)
            self.tasks_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.reload_if_changed(force=True)
            updated = next((t for t in self._cached_tasks if t.line_number == target.line_number), None)
            return asdict(updated) if updated else None

    def delete_task(self, task_id: str) -> bool:
        with self._lock:
            self.reload_if_changed()
            target = next((t for t in self._cached_tasks if t.id == task_id), None)
            if not target:
                return False

            lines = self.tasks_path.read_text(encoding="utf-8").splitlines()
            idx = target.line_number - 1
            if idx < 0 or idx >= len(lines):
                return False

            del lines[idx]
            self.tasks_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.reload_if_changed(force=True)
            return True


tasks_service = TasksService()
