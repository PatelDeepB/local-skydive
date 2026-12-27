"""Safety checks, confirmation gating, sensitive-window blocking, and kill switch."""

from __future__ import annotations

import ctypes
import sys

from local_skydive.config import BLOCKED_PAID_MODEL_PATTERNS, SENSITIVE_WINDOW_KEYWORDS, AppSettings
from local_skydive.models import (
    ActionKind,
    KillSwitchError,
    PaidModelBlockedError,
    PlannedAction,
    RiskLevel,
)

RISKY_CONTROL_WORDS: tuple[str, ...] = (
    "delete",
    "remove",
    "pay",
    "purchase",
    "buy",
    "transfer",
    "send",
    "submit",
    "uninstall",
    "format",
    "confirm order",
)

CONFIRM_ACTION_KINDS: frozenset[ActionKind] = frozenset(
    {
        ActionKind.WINDOW_CLOSE,
        ActionKind.ORGANIZE_DOWNLOADS,
    }
)


def is_sensitive_window(window_title: str, process_name: str = "") -> bool:
    """Return True when the active window likely contains passwords or financial data."""
    haystack = f"{window_title} {process_name}".lower()
    return any(keyword in haystack for keyword in SENSITIVE_WINDOW_KEYWORDS)


def classify_risk(action: PlannedAction, settings: AppSettings) -> RiskLevel:
    """Classify an action as safe, requiring confirmation, or blocked."""
    if action.kind in CONFIRM_ACTION_KINDS:
        return RiskLevel.CONFIRM
    target_text = f"{action.target} {action.reason}".lower()
    if any(word in target_text for word in RISKY_CONTROL_WORDS):
        return RiskLevel.CONFIRM
    if settings.confirm_all_clicks and action.kind in {
        ActionKind.CLICK_CONTROL,
        ActionKind.CLICK_POINT,
        ActionKind.TYPE_IN_CONTROL,
        ActionKind.TYPE_TEXT,
    }:
        return RiskLevel.CONFIRM
    return RiskLevel.SAFE


def validate_cloud_model_is_free(model_id: str, free_only: bool = True) -> None:
    """Block known paid cloud model IDs when free-only guardrail is enabled."""
    if not free_only:
        return
    normalized = model_id.strip().lower()
    if not normalized:
        raise PaidModelBlockedError("Cloud model ID cannot be empty.")
    if any(pattern in normalized for pattern in BLOCKED_PAID_MODEL_PATTERNS):
        raise PaidModelBlockedError(
            f"Blocked model '{model_id}' under free-only mode. "
            "Use a free model such as 'gemini-3.8-flash' or local 'qwen3.5:2b'."
        )


def is_escape_pressed() -> bool:
    """Return True when Escape is currently held down on Windows."""
    if sys.platform != "win32":
        return False
    vk_escape = 0x1B
    key_state = ctypes.windll.user32.GetAsyncKeyState(vk_escape)
    return bool(key_state & 0x8000)


class EscapeKillSwitch:
    """Track rapid Escape presses to halt automation immediately."""

    def __init__(self, required_presses: int = 2) -> None:
        self._required_presses = required_presses
        self._press_count = 0

    def reset(self) -> None:
        """Clear accumulated Escape presses."""
        self._press_count = 0

    def check(self, escape_down: bool | None = None) -> None:
        """Raise KillSwitchError once required Escape presses are detected."""
        pressed = is_escape_pressed() if escape_down is None else escape_down
        if not pressed:
            return
        self._press_count += 1
        if self._press_count >= self._required_presses:
            self._press_count = 0
            raise KillSwitchError("Stopped immediately by Esc+Esc kill switch.")
