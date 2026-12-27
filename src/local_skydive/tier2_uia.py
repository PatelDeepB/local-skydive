"""Tier 2 planner: Windows UI Automation + Qwen 3.5 text-only action selection."""

from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Any

from local_skydive.config import AppSettings
from local_skydive.models import (
    ActionKind,
    PlannedAction,
    SafetyBlockedError,
    UiControl,
    UiSnapshot,
)
from local_skydive.ollama_client import OllamaClient
from local_skydive.safety import is_sensitive_window
from local_skydive.uia_bridge import format_controls_for_prompt

EDITABLE_CONTROL_TYPES: frozenset[str] = frozenset({"Edit", "Document", "ComboBox"})

TIER2_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["click_control", "type_in_control", "escalate_vision", "answer"]},
        "ref": {"type": ["integer", "null"]},
        "text": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["decision", "ref", "text", "reason"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = (
    "You control Windows using a numbered list of UI Automation controls. "
    "Return strict JSON with keys: decision, ref, text, reason. "
    "Rules:\n"
    "1. click_control: click an existing Button, TabItem, MenuItem, Hyperlink, CheckBox, or ListItem.\n"
    "2. type_in_control: ONLY when the user explicitly asks to type text into an Edit/Document/ComboBox.\n"
    "3. escalate_vision: ONLY when the target is missing from Controls or requires seeing pixels.\n"
    "4. answer: when the user only asks a question answered by the control list.\n"
    "Examples:\n"
    '- Request: "save my file as csv" -> {"decision":"click_control","ref":9,"text":"","reason":"Export CSV button"}\n'
    '- Request: "change display theme" -> {"decision":"click_control","ref":8,"text":"","reason":"Options button"}\n'
    '- Request: "write cats in the filter" -> {"decision":"type_in_control","ref":7,"text":"cats","reason":"Filter Edit"}\n'
    '- Request: "click the logo icon" -> {"decision":"escalate_vision","ref":null,"text":"","reason":"No logo control"}'
)


def try_direct_control_match(command: str, snapshot: UiSnapshot) -> PlannedAction | None:
    """Resolve unambiguous 'click <name>' commands in milliseconds with 0 LLM calls."""
    pattern = r"^(?:click|press|tap|select|open)\s+(?:the\s+)?(.+?)(?:\s+button|\s+tab|\s+link)?$"
    match = re.match(pattern, command.strip(), flags=re.IGNORECASE)
    if not match:
        return None
    query = match.group(1).strip().strip("\"'").lower()
    if not query:
        return None

    best_control: UiControl | None = None
    best_score = 0.0
    for control in snapshot.controls:
        if not control.is_enabled or control.is_password or not control.name:
            continue
        name = control.name.strip().lower()
        if name == query:
            best_control, best_score = control, 1.0
            break
        score = SequenceMatcher(None, query, name).ratio()
        if query in name:
            score = max(score, 0.9)
        if score > best_score:
            best_control, best_score = control, score

    if best_control is None or best_score < 0.84:
        return None
    center_x, center_y = best_control.rect.center
    return PlannedAction(
        kind=ActionKind.CLICK_CONTROL,
        target=best_control.name,
        control_ref=best_control.ref,
        x=center_x,
        y=center_y,
        reason=f"Direct UIA match for '{best_control.name}' (score {best_score:.2f}).",
    )


def plan_tier2_action(
    command: str,
    snapshot: UiSnapshot,
    settings: AppSettings,
    ollama_client: OllamaClient | None = None,
) -> tuple[PlannedAction | None, int, str]:
    """Return (planned_action_or_None_to_escalate, llm_calls, model_used)."""
    if is_sensitive_window(snapshot.window_title, snapshot.process_name):
        raise SafetyBlockedError(
            f"Blocked reading sensitive window '{snapshot.window_title}'."
        )
    if not snapshot.controls:
        return (None, 0, "")

    direct = try_direct_control_match(command, snapshot)
    if direct is not None:
        return (direct, 0, "uia_direct")

    client = ollama_client or OllamaClient(
        base_url=settings.ollama_base_url,
        timeout_sec=settings.request_timeout_sec,
        num_ctx=settings.ollama_num_ctx,
    )
    prompt = f"{format_controls_for_prompt(snapshot)}\n\nUser request: {command}"
    decision = client.chat_json(
        model=settings.text_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        json_schema=TIER2_JSON_SCHEMA,
    )
    action = _decision_to_action(decision, snapshot)
    return (action, 1, settings.text_model)


def _decision_to_action(decision: dict[str, Any], snapshot: UiSnapshot) -> PlannedAction | None:
    kind = str(decision.get("decision", ""))
    reason = str(decision.get("reason", ""))
    text = str(decision.get("text", ""))
    ref_value = decision.get("ref")

    if kind == "escalate_vision":
        return None
    if kind == "answer":
        return PlannedAction(kind=ActionKind.ANSWER, text=text or reason, reason=reason)
    if kind not in {"click_control", "type_in_control"} or not isinstance(ref_value, int):
        return None

    control = next((item for item in snapshot.controls if item.ref == ref_value), None)
    if control is None or control.is_password or not control.is_enabled:
        return None
    action_kind = ActionKind.CLICK_CONTROL if kind == "click_control" else ActionKind.TYPE_IN_CONTROL
    if action_kind == ActionKind.TYPE_IN_CONTROL and control.control_type not in EDITABLE_CONTROL_TYPES:
        return None

    center_x, center_y = control.rect.center
    return PlannedAction(
        kind=action_kind,
        target=control.name,
        text=text if action_kind == ActionKind.TYPE_IN_CONTROL else "",
        control_ref=control.ref,
        x=center_x,
        y=center_y,
        reason=reason or f"Selected control [{control.ref}] '{control.name}'.",
    )
