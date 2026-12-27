"""Unit tests for cropped JPEG encoding, coordinate mapping, and Tier 3 vision fallback."""

from __future__ import annotations

from typing import Any

from PIL import Image
import pytest

from local_skydive.config import AppSettings
from local_skydive.image_utils import encode_pil_image, map_normalized_point
from local_skydive.models import ActionKind, PaidModelBlockedError, Rect
from local_skydive.tier3_vision import plan_tier3_action


class FakeVisionOllama:
    """Stub Ollama vision boundary."""

    def __init__(self, response: dict[str, Any]) -> None:
        self._response = response
        self.last_images_count = 0

    def chat_json(self, model: str, messages: list[dict[str, Any]], json_schema: dict[str, Any]) -> dict[str, Any]:
        self.last_images_count = len(messages[-1].get("images", []))
        return self._response


def test_should_downscale_screenshot_to_max_edge() -> None:
    image = Image.new("RGB", (1920, 1080), color=(240, 240, 240))
    encoded = encode_pil_image(image, Rect(left=0, top=0, width=1920, height=1080), max_edge_px=640, jpeg_quality=70)
    assert max(encoded.width_px, encoded.height_px) == 640
    assert encoded.height_px == 360
    assert encoded.byte_size > 0


def test_should_map_normalized_point_with_window_offset() -> None:
    region = Rect(left=100, top=200, width=1001, height=501)
    assert map_normalized_point(500, 500, region) == (600, 450)
    assert map_normalized_point(0, 1000, region) == (100, 700)


def test_should_plan_local_qwen35_vision_click() -> None:
    image = Image.new("RGB", (640, 360), color=(30, 30, 30))
    encoded = encode_pil_image(image, Rect(left=0, top=0, width=1001, height=501))
    stub = FakeVisionOllama({"decision": "click_point", "x": 250, "y": 500, "text": "", "reason": "Red icon"})

    action, calls, model_used = plan_tier3_action("click red icon", encoded, AppSettings(), ollama_client=stub)

    assert action is not None
    assert action.kind == ActionKind.CLICK_POINT
    assert (action.x, action.y) == (250, 250)
    assert calls == 1
    assert model_used == "qwen3.5:2b"
    assert stub.last_images_count == 1


def test_should_block_paid_gemini_model_in_tier3() -> None:
    image = Image.new("RGB", (320, 240), color=(255, 255, 255))
    encoded = encode_pil_image(image, Rect(left=0, top=0, width=320, height=240))
    settings = AppSettings(gemini_api_key="dummy-key", gemini_model="gemini-4-neon", free_only_guardrail=True)
    with pytest.raises(PaidModelBlockedError):
        plan_tier3_action("describe screen", encoded, settings)
