"""ULTRON single-command local and production launcher (`python main.py`)."""

from __future__ import annotations

import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()


def main() -> None:
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("PORT") or os.getenv("APP_PORT") or "8000")
    reload_mode = os.getenv("APP_ENV", "development").lower() == "development" and os.getenv("ULTRON_RELOAD", "0") == "1"
    uvicorn.run("backend.app:app", host=host, port=port, reload=reload_mode, log_level="info")


if __name__ == "__main__":
    main()
