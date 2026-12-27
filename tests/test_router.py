"""Unit tests for the full 3-tier DesktopRouter."""

from __future__ import annotations

from typing import Any

from PIL import Image
import pytest

from local_skydive.config import AppSettings
from local_skydive.image_utils import encode_pil_image
from local_skydive.models import (
    ActionKind,
    PlannedAction,
    Rect,
    SafetyBlockedError,
    Tier,
    UiControl,
    UiSnapshot,
)
from local_skydive.router import DesktopRouter


class FakeOllama:
    """Stub Ollama returning queued JSON decisions."""

    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def chat_json(self, model: str, messages: list[dict[str, Any]], json_schema: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        return self._responses.pop(0)


def _snapshot(title: str = "Notes") -> UiSnapshot:
    return UiSnapshot(
        window_title=title,
        process_name="notepad.exe",
        window_rect=Rect(left=0, top=0, width=1001, height=501),
        controls=(
            UiControl(ref=1, name="Save", control_type="Button", rect=Rect(left=10, top=10, width=80, height=30)),
        ),
    )


def _screenshot(_snap: UiSnapshot | None) -> Any:
    return encode_pil_image(Image.new("RGB", (640, 360)), Rect(left=0, top=0, width=1001, height=501))


def test_should_short_circuit_tier1_with_zero_llm_calls() -> None:
    executed: list[PlannedAction] = []
    router = DesktopRouter(
        AppSettings(),
        ui_capture=_snapshot,
        screen_capture=_screenshot,
        executor=lambda act: (executed.append(act), "ok")[1],
        ollama_client=FakeOllama([]),
    )
    result = router.handle("mute")
    assert result.tier == Tier.TIER1_INSTANT
    assert result.llm_calls == 0
    assert result.executed is True
    assert len(executed) == 1


def test_should_escalate_from_tier2_to_tier3_vision() -> None:
    fake = FakeOllama(
        [
            {"decision": "escalate_vision", "ref": None, "text": "", "reason": "Missing from UIA"},
            {"decision": "click_point", "x": 500, "y": 500, "text": "", "reason": "Canvas star"},
        ]
    )
    router = DesktopRouter(
        AppSettings(),
        ui_capture=_snapshot,
        screen_capture=_screenshot,
        executor=lambda act: "clicked",
        ollama_client=fake,
    )
    result = router.handle("click the yellow star icon")
    assert result.tier == Tier.TIER3_VISION
    assert result.action.kind == ActionKind.CLICK_POINT
    assert (result.action.x, result.action.y) == (500, 250)
    assert result.llm_calls == 2


def test_should_block_sensitive_window_before_vision_fallback() -> None:
    router = DesktopRouter(
        AppSettings(),
        ui_capture=lambda: _snapshot("1Password - Personal"),
        screen_capture=_screenshot,
        executor=lambda act: "should not run",
        ollama_client=FakeOllama([]),
    )
    with pytest.raises(SafetyBlockedError):
        router.handle("click the blue button")


def test_should_pause_risky_action_without_confirmation() -> None:
    router = DesktopRouter(
        AppSettings(),
        ui_capture=_snapshot,
        screen_capture=_screenshot,
        executor=lambda act: "should not run",
        ollama_client=FakeOllama([]),
    )
    result = router.handle("close window")
    assert result.mode == "needs_confirmation"
    assert result.executed is False
