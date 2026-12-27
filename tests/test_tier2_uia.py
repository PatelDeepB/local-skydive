"""Unit tests for Tier 2 UIA direct matching and Qwen 3.5 planning."""

from __future__ import annotations

from typing import Any

import pytest

from local_skydive.config import AppSettings
from local_skydive.models import ActionKind, Rect, SafetyBlockedError, UiControl, UiSnapshot
from local_skydive.tier2_uia import plan_tier2_action


class FakeOllamaClient:
    """Stub Ollama boundary returning a predetermined JSON decision."""

    def __init__(self, response: dict[str, Any]) -> None:
        self._response = response
        self.calls = 0

    def chat_json(self, model: str, messages: list[dict[str, Any]], json_schema: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        return self._response


def _sample_snapshot(title: str = "Editor") -> UiSnapshot:
    return UiSnapshot(
        window_title=title,
        process_name="notepad.exe",
        window_rect=Rect(left=0, top=0, width=1000, height=700),
        controls=(
            UiControl(ref=1, name="Save", control_type="Button", rect=Rect(left=100, top=40, width=80, height=30)),
            UiControl(ref=2, name="Search", control_type="Edit", rect=Rect(left=200, top=40, width=200, height=30)),
        ),
    )


def test_should_block_sensitive_window_before_calling_llm() -> None:
    fake = FakeOllamaClient({"decision": "escalate_vision", "ref": None, "text": "", "reason": ""})
    with pytest.raises(SafetyBlockedError):
        plan_tier2_action("click Save", _sample_snapshot("Bitwarden Vault"), AppSettings(), ollama_client=fake)
    assert fake.calls == 0


def test_should_match_button_directly_with_zero_llm_calls() -> None:
    fake = FakeOllamaClient({"decision": "escalate_vision", "ref": None, "text": "", "reason": ""})
    action, calls, model_used = plan_tier2_action("click the Save button", _sample_snapshot(), AppSettings(), ollama_client=fake)
    assert action is not None
    assert action.kind == ActionKind.CLICK_CONTROL
    assert (action.x, action.y) == (140, 55)
    assert calls == 0
    assert model_used == "uia_direct"


def test_should_use_qwen35_for_targeted_typing() -> None:
    fake = FakeOllamaClient({"decision": "type_in_control", "ref": 2, "text": "hello", "reason": "Search input"})
    settings = AppSettings()
    action, calls, model_used = plan_tier2_action("type hello in the search bar", _sample_snapshot(), settings, ollama_client=fake)
    assert action is not None
    assert action.kind == ActionKind.TYPE_IN_CONTROL
    assert action.text == "hello"
    assert (action.x, action.y) == (300, 55)
    assert calls == 1
    assert model_used == "qwen3.5:2b"


def test_should_escalate_to_vision_when_llm_requests_it() -> None:
    fake = FakeOllamaClient({"decision": "escalate_vision", "ref": None, "text": "", "reason": "Unlabeled canvas icon"})
    action, calls, _ = plan_tier2_action("click the cat drawing", _sample_snapshot(), AppSettings(), ollama_client=fake)
    assert action is None
    assert calls == 1


def test_should_reject_type_in_control_targeting_a_button() -> None:
    fake = FakeOllamaClient({"decision": "type_in_control", "ref": 1, "text": "oops", "reason": "Wrong control type"})
    action, calls, _ = plan_tier2_action("save my file", _sample_snapshot(), AppSettings(), ollama_client=fake)
    assert action is None
    assert calls == 1
