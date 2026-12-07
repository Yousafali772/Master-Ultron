"""FastAPI application entrypoint, WebSocket hub, and PWA static serving."""

from __future__ import annotations

import base64
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import PATHS, get_env
from backend.routers import (
    approvals,
    auth,
    business,
    chat,
    dashboard,
    integrations,
    memory,
    monitoring,
    settings,
    tasks,
    voice,
)
from backend.security import is_auth_enabled, verify_access_token
from database.db import SessionLocal, init_db
from services.gemini_service import chat_with_ultron
from services.memory_service import bootstrap_memories_from_json
from services.monitor_service import monitor_manager
from services.settings_service import sync_integration_statuses
from services.tasks_service import tasks_service
from services.voice_service import synthesize_speech

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("ultron.app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    tasks_service.reload_if_changed(force=True)
    db = SessionLocal()
    try:
        bootstrap_memories_from_json(db)
        sync_integration_statuses(db)
    finally:
        db.close()
    monitor_manager.start()
    yield
    monitor_manager.stop()


def create_app() -> FastAPI:
    app = FastAPI(
        title="ULTRON AI Command Center",
        description="Personal & Business AI Voice Assistant for WebRyva",
        version="1.0.0",
        lifespan=lifespan,
    )

    frontend_origin = get_env("FRONTEND_URL", "")
    allow_origins = ["*"] if not frontend_origin else [frontend_origin, "http://localhost:5173", "http://localhost:8000"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for r in (
        auth.router,
        chat.router,
        voice.router,
        tasks.router,
        memory.router,
        dashboard.router,
        business.router,
        integrations.router,
        monitoring.router,
        approvals.router,
        settings.router,
    ):
        app.include_router(r)

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ONLINE", "app": "ULTRON", "tasks_file_exists": tasks_service.tasks_path.exists()}

    @app.websocket("/ws/ultron")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        if is_auth_enabled():
            tok = websocket.query_params.get("token", "")
            if not verify_access_token(tok):
                await websocket.close(code=1008)
                return
        await websocket.accept()
        await websocket.send_json({"type": "status", "status": "ONLINE", "message": "ULTRON // ONLINE"})
        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    data = {"message": raw}
                msg = str(data.get("message", "")).strip()
                session_id = str(data.get("session_id", "default"))
                speak = bool(data.get("speak", False))
                if not msg:
                    continue

                db = SessionLocal()
                try:
                    res = chat_with_ultron(db, msg, session_id=session_id)
                    if speak and res.get("reply"):
                        tts = synthesize_speech(db, res["reply"])
                        if tts.get("ok"):
                            res["audio_base64"] = base64.b64encode(tts["audio_bytes"]).decode("ascii")
                            res["audio_mime_type"] = tts["mime_type"]
                        else:
                            res["tts_error"] = tts.get("error")
                finally:
                    db.close()

                await websocket.send_json({"type": "chat_reply", **res})
        except WebSocketDisconnect:
            logger.info("WebSocket client disconnected")

    # Serve built React PWA (prefer frontend/dist, fallback to static/)
    dist_dir = _resolve_frontend_dir()
    if dist_dir and (dist_dir / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("ws/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        active_dir = _resolve_frontend_dir()
        if active_dir:
            candidate = (active_dir / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(active_dir.resolve())):
                return FileResponse(str(candidate))
            index_file = active_dir / "index.html"
            if index_file.exists():
                return FileResponse(str(index_file))
        return JSONResponse(
            {
                "app": "ULTRON",
                "status": "ONLINE",
                "message": "Backend is running. Build frontend (`cd frontend && npm run build`) to serve the HUD UI.",
            }
        )

    return app


def _resolve_frontend_dir() -> Path | None:
    if PATHS.frontend_dist_dir.exists() and (PATHS.frontend_dist_dir / "index.html").exists():
        return PATHS.frontend_dist_dir
    if PATHS.static_dir.exists() and (PATHS.static_dir / "index.html").exists():
        return PATHS.static_dir
    return None


app = create_app()
