"""Domain models, action schemas, and typed errors for Local Skydive."""

from __future__ import annotations

from enum import Enum
from typing import Literal, NewType

from pydantic import BaseModel, ConfigDict, Field

ControlRef = NewType("ControlRef", int)
TraceId = NewType("TraceId", str)


class LocalSkydiveError(Exception):
    """Base typed error for all Local Skydive failures."""


class SafetyBlockedError(LocalSkydiveError):
    """Raised when an action is blocked by safety or sensitive-app rules."""


class KillSwitchError(LocalSkydiveError):
    """Raised when the user presses the emergency kill switch (Esc+Esc)."""


class ModelBackendError(LocalSkydiveError):
    """Raised when a local or cloud model backend cannot fulfill a request."""


class PaidModelBlockedError(LocalSkydiveError):
    """Raised when a configured cloud model is not allowed under free-only mode."""


class Tier(str, Enum):
    """Execution tier ordered from fastest/cheapest to heaviest."""

    TIER1_INSTANT = "tier1_instant"
    TIER2_UIA_TEXT = "tier2_uia_text"
    TIER3_VISION = "tier3_vision"


class ActionKind(str, Enum):
    """Supported desktop action types."""

    LAUNCH_APP = "launch_app"
    OPEN_URL = "open_url"
    OPEN_FOLDER = "open_folder"
    VOLUME_UP = "volume_up"
    VOLUME_DOWN = "volume_down"
    VOLUME_MUTE = "volume_mute"
    MEDIA_PLAY_PAUSE = "media_play_pause"
    MEDIA_NEXT = "media_next"
    MEDIA_PREV = "media_prev"
    WINDOW_MINIMIZE = "window_minimize"
    WINDOW_MAXIMIZE = "window_maximize"
    WINDOW_SNAP_LEFT = "window_snap_left"
    WINDOW_SNAP_RIGHT = "window_snap_right"
    WINDOW_CLOSE = "window_close"
    SWITCH_WINDOW = "switch_window"
    SCROLL = "scroll"
    PRESS_HOTKEY = "press_hotkey"
    CLICK_CONTROL = "click_control"
    TYPE_IN_CONTROL = "type_in_control"
    CLICK_POINT = "click_point"
    TYPE_TEXT = "type_text"
    ORGANIZE_DOWNLOADS = "organize_downloads"
    ANSWER = "answer"


class RiskLevel(str, Enum):
    """Safety classification for desktop actions."""

    SAFE = "safe"
    CONFIRM = "confirm"
    BLOCKED = "blocked"


class Rect(BaseModel):
    """Screen-space bounding box in pixels."""

    model_config = ConfigDict(frozen=True)

    left: int
    top: int
    width: int = Field(ge=0)
    height: int = Field(ge=0)

    @property
    def center(self) -> tuple[int, int]:
        """Return the center coordinate of the rectangle."""
        return (self.left + self.width // 2, self.top + self.height // 2)


class UiControl(BaseModel):
    """Accessible control discovered from the foreground Windows UI tree."""

    model_config = ConfigDict(frozen=True)

    ref: int = Field(ge=1)
    name: str
    control_type: str
    rect: Rect
    is_enabled: bool = True
    is_password: bool = False
    value_preview: str = ""


class UiSnapshot(BaseModel):
    """Compact snapshot of the active foreground window's controls."""

    model_config = ConfigDict(frozen=True)

    window_title: str
    process_name: str
    window_rect: Rect
    controls: tuple[UiControl, ...] = ()
    capture_ms: float = 0.0


class PlannedAction(BaseModel):
    """Single validated desktop action produced by any router tier."""

    model_config = ConfigDict(frozen=True)

    kind: ActionKind
    reason: str
    target: str = ""
    text: str = ""
    control_ref: int | None = None
    x: int | None = None
    y: int | None = None
    amount: int = 1
    keys: tuple[str, ...] = ()
    risk: RiskLevel = RiskLevel.SAFE


class RouteResult(BaseModel):
    """Outcome of routing and optionally executing a user command."""

    model_config = ConfigDict(frozen=True)

    trace_id: str
    command: str
    tier: Tier
    action: PlannedAction
    executed: bool
    dry_run: bool
    message: str
    latency_ms: float
    llm_calls: int = 0
    model_used: str = ""
    mode: Literal["ok", "needs_confirmation", "blocked", "unhandled"] = "ok"
