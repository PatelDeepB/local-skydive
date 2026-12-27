"""Loopback FastAPI server for the Local Skydive HUD (/api/v1/ and /health)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from local_skydive.config import AppSettings, load_settings
from local_skydive.models import (
    KillSwitchError,
    LocalSkydiveError,
    PaidModelBlockedError,
    PlannedAction,
    RouteResult,
    SafetyBlockedError,
)
from local_skydive.ollama_client import OllamaClient
from local_skydive.router import DesktopRouter
from local_skydive.voice import is_voice_available, transcribe_audio_bytes
from local_skydive.windows_actions import execute_action

STATIC_DIR = Path(__file__).resolve().parent / "static"


class CommandRequest(BaseModel):
    """Incoming command request payload."""

    command: str = Field(min_length=1, max_length=500)
    dry_run: bool = False
    confirm_all_clicks: bool = False


class ConfirmRequest(BaseModel):
    """Approval or cancellation payload for a pending risky action."""

    confirmation_id: str = Field(min_length=4, max_length=64)
    approve: bool


def create_app(
    settings: AppSettings | None = None,
    router_factory: Any = None,
) -> FastAPI:
    """Create the Local Skydive FastAPI application bound to loopback."""
    active_settings = settings or load_settings()
    pending_actions: dict[str, PlannedAction] = {}
    app = FastAPI(title="Local Skydive", version="0.2.0")

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health() -> dict[str, Any]:
        ollama = OllamaClient(active_settings.ollama_base_url)
        reachable = ollama.is_reachable()
        models = ollama.list_models() if reachable else []
        return {
            "status": "ok" if reachable else "degraded",
            "ollama_reachable": reachable,
            "model_ready": active_settings.text_model in models,
            "text_model": active_settings.text_model,
            "voice_available": is_voice_available(),
        }

    @app.get("/api/v1/status")
    def get_status() -> dict[str, Any]:
        return {
            "text_model": active_settings.text_model,
            "vision_model": active_settings.vision_model,
            "vision_max_edge_px": active_settings.vision_max_edge_px,
            "free_only_guardrail": active_settings.free_only_guardrail,
            "gemini_fallback_configured": bool(active_settings.gemini_api_key),
            "voice_available": is_voice_available(),
        }

    @app.post("/api/v1/command")
    def run_command(request: CommandRequest) -> dict[str, Any]:
        cleaned = request.command.strip()
        if not cleaned:
            raise HTTPException(status_code=400, detail="Command cannot be blank.")
        per_req_settings = active_settings.model_copy(
            update={
                "dry_run": request.dry_run,
                "confirm_all_clicks": request.confirm_all_clicks,
            }
        )
        router = router_factory(per_req_settings) if router_factory else DesktopRouter(per_req_settings)
        try:
            result: RouteResult = router.handle(cleaned, dry_run=request.dry_run, confirm=lambda _act: False)
        except (SafetyBlockedError, PaidModelBlockedError) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KillSwitchError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except LocalSkydiveError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        payload = result.model_dump()
        if result.mode == "needs_confirmation":
            confirmation_id = uuid.uuid4().hex[:12]
            pending_actions[confirmation_id] = result.action
            payload["confirmation_id"] = confirmation_id
        return payload

    @app.post("/api/v1/confirm")
    def confirm_action(request: ConfirmRequest) -> dict[str, Any]:
        action = pending_actions.pop(request.confirmation_id, None)
        if action is None:
            raise HTTPException(status_code=404, detail="Pending confirmation not found or expired.")
        if not request.approve:
            return {"executed": False, "message": "Action cancelled by user."}
        try:
            message = execute_action(action)
        except LocalSkydiveError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return {"executed": True, "message": message}

    @app.post("/api/v1/voice/transcribe")
    async def transcribe_voice(audio: UploadFile = File(...)) -> dict[str, str]:
        raw = await audio.read()
        if len(raw) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Audio clip exceeds 10 MB limit.")
        suffix = Path(audio.filename or "clip.webm").suffix.lower() or ".webm"
        try:
            transcript = transcribe_audio_bytes(raw, suffix=suffix)
        except LocalSkydiveError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {"transcript": transcript}

    return app
