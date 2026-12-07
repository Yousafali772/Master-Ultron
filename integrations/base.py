"""Shared helpers for modular API integrations."""

from __future__ import annotations

from typing import Any


def awaiting_config(service: str, missing_keys: list[str], note: str = "") -> dict[str, Any]:
    return {
        "ok": False,
        "status": "awaiting_config",
        "service": service,
        "missing_keys": missing_keys,
        "message": note or f"{service} is awaiting configuration ({', '.join(missing_keys)}).",
    }
