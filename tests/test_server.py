"""API tests for the Local Skydive loopback FastAPI server."""

from __future__ import annotations

from fastapi.testclient import TestClient

from local_skydive.config import AppSettings
from local_skydive.models import PlannedAction, Rect, UiSnapshot
from local_skydive.router import DesktopRouter
from local_skydive.server import create_app


def _make_stub_router(settings: AppSettings) -> DesktopRouter:
    executed: list[PlannedAction] = []
    return DesktopRouter(
        settings,
        ui_capture=lambda: UiSnapshot(
            window_title="Test",
            process_name="notepad.exe",
            window_rect=Rect(left=0, top=0, width=800, height=600),
            controls=(),
        ),
        executor=lambda act: (executed.append(act), f"ran {act.kind.value}")[1],
    )


def test_should_return_status_with_qwen35_default() -> None:
    app = create_app(AppSettings(), router_factory=_make_stub_router)
    client = TestClient(app)

    response = client.get("/api/v1/status")

    assert response.status_code == 200
    assert response.json()["text_model"] == "qwen3.5:2b"


def test_should_reject_blank_command_with_400() -> None:
    app = create_app(AppSettings(), router_factory=_make_stub_router)
    client = TestClient(app)

    response = client.post("/api/v1/command", json={"command": "   "})

    assert response.status_code == 400


def test_should_run_tier1_dry_run_command() -> None:
    app = create_app(AppSettings(), router_factory=_make_stub_router)
    client = TestClient(app)

    response = client.post("/api/v1/command", json={"command": "open Notepad", "dry_run": True})

    assert response.status_code == 200
    payload = response.json()
    assert payload["tier"] == "tier1_instant"
    assert payload["llm_calls"] == 0
    assert payload["dry_run"] is True


def test_should_require_confirmation_for_close_window() -> None:
    app = create_app(AppSettings(), router_factory=_make_stub_router)
    client = TestClient(app)

    response = client.post("/api/v1/command", json={"command": "close window", "dry_run": False})

    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "needs_confirmation"
    confirm_id = payload["confirmation_id"]

    cancel = client.post("/api/v1/confirm", json={"confirmation_id": confirm_id, "approve": False})
    assert cancel.status_code == 200
    assert cancel.json()["executed"] is False
