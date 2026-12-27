"""Three-tier router orchestrating Instant -> UIA Text -> Cropped Vision fallback."""

from __future__ import annotations

from collections.abc import Callable
import time
import uuid

from local_skydive.config import AppSettings
from local_skydive.image_utils import EncodedScreenshot, capture_region_jpeg
from local_skydive.logger import get_logger
from local_skydive.models import (
    ActionKind,
    LocalSkydiveError,
    PlannedAction,
    RiskLevel,
    RouteResult,
    SafetyBlockedError,
    Tier,
    UiSnapshot,
)
from local_skydive.ollama_client import OllamaClient
from local_skydive.safety import EscapeKillSwitch, classify_risk, is_sensitive_window
from local_skydive.tier1_instant import parse_instant_command
from local_skydive.tier2_uia import plan_tier2_action
from local_skydive.tier3_vision import plan_tier3_action
from local_skydive.uia_bridge import capture_foreground_ui
from local_skydive.windows_actions import execute_action

ConfirmFn = Callable[[PlannedAction], bool]
ExecutorFn = Callable[[PlannedAction], str]
UiCaptureFn = Callable[[], UiSnapshot]
ScreenCaptureFn = Callable[[UiSnapshot | None], EncodedScreenshot]

_logger = get_logger("local_skydive.router")


class DesktopRouter:
    """Routes commands from fastest deterministic layer to heaviest vision fallback."""

    def __init__(
        self,
        settings: AppSettings,
        *,
        ui_capture: UiCaptureFn = capture_foreground_ui,
        screen_capture: ScreenCaptureFn | None = None,
        executor: ExecutorFn = execute_action,
        ollama_client: OllamaClient | None = None,
    ) -> None:
        self._settings = settings
        self._ui_capture = ui_capture
        self._screen_capture = screen_capture or self._default_screen_capture
        self._executor = executor
        self._ollama_client = ollama_client
        self._kill_switch = EscapeKillSwitch(required_presses=2)

    def _default_screen_capture(self, snapshot: UiSnapshot | None) -> EncodedScreenshot:
        region = snapshot.window_rect if snapshot else None
        return capture_region_jpeg(
            window_rect=region,
            max_edge_px=self._settings.vision_max_edge_px,
            jpeg_quality=self._settings.vision_jpeg_quality,
        )

    def handle(
        self,
        command: str,
        *,
        dry_run: bool | None = None,
        confirm: ConfirmFn | None = None,
    ) -> RouteResult:
        """Plan and optionally execute a command across Tier 1 -> Tier 2 -> Tier 3."""
        trace_id = uuid.uuid4().hex[:12]
        start_ns = time.perf_counter_ns()
        effective_dry_run = self._settings.dry_run if dry_run is None else dry_run
        self._kill_switch.check()

        tier, action, llm_calls, model_used = self._resolve_action(command)
        if action is None:
            return self._build_unhandled(trace_id, command, start_ns, llm_calls, model_used)

        result = self._finalize_action(
            trace_id=trace_id,
            command=command,
            tier=tier,
            action=action,
            llm_calls=llm_calls,
            model_used=model_used,
            dry_run=effective_dry_run,
            confirm=confirm,
            start_ns=start_ns,
        )
        _logger.info(
            "Routed command",
            extra={
                "trace_id": trace_id,
                "context": {
                    "tier": result.tier.value,
                    "action": result.action.kind.value,
                    "latency_ms": result.latency_ms,
                    "llm_calls": result.llm_calls,
                    "model": result.model_used,
                    "mode": result.mode,
                },
            },
        )
        return result

    def _resolve_action(self, command: str) -> tuple[Tier, PlannedAction | None, int, str]:
        instant_action = parse_instant_command(command)
        if instant_action is not None:
            return (Tier.TIER1_INSTANT, instant_action, 0, "tier1_rules")

        total_calls = 0
        snapshot: UiSnapshot | None = None
        try:
            snapshot = self._ui_capture()
            if is_sensitive_window(snapshot.window_title, snapshot.process_name):
                raise SafetyBlockedError(f"Blocked sensitive window '{snapshot.window_title}'.")
            tier2_action, calls, model_used = plan_tier2_action(
                command, snapshot, self._settings, ollama_client=self._ollama_client
            )
            total_calls += calls
            if tier2_action is not None:
                return (Tier.TIER2_UIA_TEXT, tier2_action, total_calls, model_used)
        except SafetyBlockedError:
            raise
        except LocalSkydiveError as exc:
            _logger.warning("Tier 2 unavailable, escalating to Tier 3: %s", exc)

        screenshot = self._screen_capture(snapshot)
        tier3_action, calls3, model3 = plan_tier3_action(
            command, screenshot, self._settings, ollama_client=self._ollama_client
        )
        return (Tier.TIER3_VISION, tier3_action, total_calls + calls3, model3)

    def _finalize_action(
        self,
        *,
        trace_id: str,
        command: str,
        tier: Tier,
        action: PlannedAction,
        llm_calls: int,
        model_used: str,
        dry_run: bool,
        confirm: ConfirmFn | None,
        start_ns: int,
    ) -> RouteResult:
        risk = classify_risk(action, self._settings)
        updated = action.model_copy(update={"risk": risk})

        if action.kind == ActionKind.ANSWER:
            return RouteResult(
                trace_id=trace_id,
                command=command,
                tier=tier,
                action=updated,
                executed=False,
                dry_run=dry_run,
                message=action.text or action.reason,
                latency_ms=self._elapsed_ms(start_ns),
                llm_calls=llm_calls,
                model_used=model_used,
                mode="ok",
            )
        if dry_run:
            return RouteResult(
                trace_id=trace_id,
                command=command,
                tier=tier,
                action=updated,
                executed=False,
                dry_run=True,
                message=f"Dry run: {action.reason}",
                latency_ms=self._elapsed_ms(start_ns),
                llm_calls=llm_calls,
                model_used=model_used,
                mode="ok",
            )
        if risk == RiskLevel.CONFIRM and self._settings.confirm_risky_actions:
            if confirm is None or not confirm(updated):
                return RouteResult(
                    trace_id=trace_id,
                    command=command,
                    tier=tier,
                    action=updated,
                    executed=False,
                    dry_run=False,
                    message=f"Confirmation required: {action.kind.value} ({action.reason})",
                    latency_ms=self._elapsed_ms(start_ns),
                    llm_calls=llm_calls,
                    model_used=model_used,
                    mode="needs_confirmation",
                )

        message = self._executor(updated)
        return RouteResult(
            trace_id=trace_id,
            command=command,
            tier=tier,
            action=updated,
            executed=True,
            dry_run=False,
            message=message,
            latency_ms=self._elapsed_ms(start_ns),
            llm_calls=llm_calls,
            model_used=model_used,
            mode="ok",
        )

    def _build_unhandled(
        self,
        trace_id: str,
        command: str,
        start_ns: int,
        llm_calls: int,
        model_used: str,
    ) -> RouteResult:
        fallback = PlannedAction(kind=ActionKind.ANSWER, reason="No safe action resolved.")
        return RouteResult(
            trace_id=trace_id,
            command=command,
            tier=Tier.TIER3_VISION,
            action=fallback,
            executed=False,
            dry_run=self._settings.dry_run,
            message="Could not determine a safe action for that request.",
            latency_ms=self._elapsed_ms(start_ns),
            llm_calls=llm_calls,
            model_used=model_used,
            mode="unhandled",
        )

    @staticmethod
    def _elapsed_ms(start_ns: int) -> float:
        return round((time.perf_counter_ns() - start_ns) / 1e6, 2)
