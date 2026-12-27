"""Unit tests for UIA snapshot formatting and safety filtering."""

from __future__ import annotations

from local_skydive.models import Rect, UiControl, UiSnapshot
from local_skydive.uia_bridge import format_controls_for_prompt


def test_should_format_controls_and_mask_password_fields() -> None:
    snapshot = UiSnapshot(
        window_title="Sign In",
        process_name="chrome.exe",
        window_rect=Rect(left=0, top=0, width=800, height=600),
        controls=(
            UiControl(ref=1, name="Save", control_type="Button", rect=Rect(left=10, top=10, width=80, height=30)),
            UiControl(ref=2, name="Password", control_type="Edit", rect=Rect(left=10, top=50, width=200, height=30), is_password=True),
        ),
    )

    formatted = format_controls_for_prompt(snapshot)

    assert '[1] Button "Save" (enabled)' in formatted
    assert "password field" in formatted
    assert 'Edit "Password"' not in formatted
