"""Tier 3 cropped vision fallback (local Qwen 3.5 or optional free Gemini Flash)."""

from __future__ import annotations

import json
from typing import Any

import httpx

from local_skydive.config import AppSettings
from local_skydive.image_utils import EncodedScreenshot, map_normalized_point
from local_skydive.models import ActionKind, ModelBackendError, PlannedAction
from local_skydive.ollama_client import OllamaClient
from local_skydive.safety import validate_cloud_model_is_free

GEMINI_OPENAI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

TIER3_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["click_point", "answer"]},
        "x": {"type": ["integer", "null"]},
        "y": {"type": ["integer", "null"]},
        "text": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["decision", "x", "y", "text", "reason"],
    "additionalProperties": False,
}

VISION_SYSTEM_PROMPT = (
    "You see a cropped Windows app screenshot. "
    "Return strict JSON only with keys: decision, x, y, text, reason. "
    "If the user asks a question (what, which, where, read, describe), set decision to 'answer', "
    "x and y to null, and put a concise reply in text. "
    "Only when asked to click, tap, press, or select an element, set decision to 'click_point' "
    "with normalized x and y from 0 to 1000 relative to the image."
)


def _call_gemini_free_vision(
    command: str,
    screenshot: EncodedScreenshot,
    settings: AppSettings,
) -> dict[str, Any]:
    validate_cloud_model_is_free(settings.gemini_model, free_only=settings.free_only_guardrail)
    payload: dict[str, Any] = {
        "model": settings.gemini_model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": command},
                    {"type": "image_url", "image_url": {"url": screenshot.data_url}},
                ],
            },
        ],
    }
    headers = {"Authorization": f"Bearer {settings.gemini_api_key}"}
    try:
        with httpx.Client(timeout=settings.request_timeout_sec) as client:
            response = client.post(GEMINI_OPENAI_URL, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        raise ModelBackendError(f"Gemini vision fallback failed: {exc}") from exc

    raw_content = str(data["choices"][0]["message"]["content"]).strip()
    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ModelBackendError(f"Gemini returned invalid JSON: {raw_content[:200]}") from exc
    if not isinstance(parsed, dict):
        raise ModelBackendError("Gemini JSON response must be an object.")
    return parsed


def plan_tier3_action(
    command: str,
    screenshot: EncodedScreenshot,
    settings: AppSettings,
    ollama_client: OllamaClient | None = None,
) -> tuple[PlannedAction | None, int, str]:
    """Run vision fallback using free Gemini Flash (if key set) or local Qwen 3.5."""
    if settings.gemini_api_key:
        decision = _call_gemini_free_vision(command, screenshot, settings)
        model_used = f"gemini:{settings.gemini_model}"
    else:
        client = ollama_client or OllamaClient(
            base_url=settings.ollama_base_url,
            timeout_sec=settings.request_timeout_sec,
            num_ctx=settings.ollama_num_ctx,
        )
        decision = client.chat_json(
            model=settings.vision_model,
            messages=[
                {"role": "system", "content": VISION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": command,
                    "images": [screenshot.base64_jpeg],
                },
            ],
            json_schema=TIER3_JSON_SCHEMA,
        )
        model_used = settings.vision_model

    return (_vision_decision_to_action(decision, screenshot), 1, model_used)


def _vision_decision_to_action(
    decision: dict[str, Any],
    screenshot: EncodedScreenshot,
) -> PlannedAction | None:
    kind = str(decision.get("decision", ""))
    reason = str(decision.get("reason", ""))
    text = str(decision.get("text", ""))
    if kind == "answer":
        return PlannedAction(kind=ActionKind.ANSWER, text=text or reason, reason=reason)
    if kind != "click_point":
        return None
    norm_x = decision.get("x")
    norm_y = decision.get("y")
    if not isinstance(norm_x, int) or not isinstance(norm_y, int):
        return None
    abs_x, abs_y = map_normalized_point(norm_x, norm_y, screenshot.region)
    return PlannedAction(
        kind=ActionKind.CLICK_POINT,
        x=abs_x,
        y=abs_y,
        target=f"({abs_x}, {abs_y})",
        reason=reason or "Vision click coordinate.",
    )
