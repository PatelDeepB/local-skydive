"""Unit tests for safety checks, kill switch, and free-model guardrails."""

from __future__ import annotations

import pytest

from local_skydive.config import AppSettings
from local_skydive.models import (
    ActionKind,
    KillSwitchError,
    PaidModelBlockedError,
    PlannedAction,
    RiskLevel,
)
from local_skydive.safety import (
    EscapeKillSwitch,
    classify_risk,
    is_sensitive_window,
    validate_cloud_model_is_free,
)


def test_should_detect_password_manager_as_sensitive() -> None:
    assert is_sensitive_window("Vault - Bitwarden", "Bitwarden.exe") is True


def test_should_allow_notepad_window() -> None:
    assert is_sensitive_window("Untitled - Notepad", "notepad.exe") is False


def test_should_require_confirmation_for_delete_control() -> None:
    settings = AppSettings()
    action = PlannedAction(kind=ActionKind.CLICK_CONTROL, target="Delete File", reason="User requested delete")
    assert classify_risk(action, settings) == RiskLevel.CONFIRM


def test_should_require_confirmation_when_confirm_all_clicks_enabled() -> None:
    settings = AppSettings(confirm_all_clicks=True)
    action = PlannedAction(kind=ActionKind.CLICK_CONTROL, target="Save", reason="Click save")
    assert classify_risk(action, settings) == RiskLevel.CONFIRM


def test_should_block_paid_models_under_free_only_guardrail() -> None:
    with pytest.raises(PaidModelBlockedError):
        validate_cloud_model_is_free("gemini-4-neon", free_only=True)
    with pytest.raises(PaidModelBlockedError):
        validate_cloud_model_is_free("amazon/nova-lite-v1", free_only=True)


def test_should_allow_free_gemini_flash_model() -> None:
    validate_cloud_model_is_free("gemini-3.8-flash", free_only=True)


def test_should_raise_kill_switch_on_double_escape() -> None:
    kill_switch = EscapeKillSwitch(required_presses=2)
    kill_switch.check(escape_down=True)
    with pytest.raises(KillSwitchError):
        kill_switch.check(escape_down=True)
