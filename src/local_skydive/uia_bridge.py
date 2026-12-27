"""Invokes the Smart-App-Control-friendly PowerShell Windows UI Automation helper."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from local_skydive.models import LocalSkydiveError, UiSnapshot


def _find_helper_script() -> Path:
    script_path = Path(__file__).resolve().parents[2] / "native" / "uia_helper.ps1"
    if not script_path.is_file():
        raise LocalSkydiveError(f"Missing UIA helper script: {script_path}")
    return script_path


def capture_foreground_ui(max_controls: int = 80, cache_dir: Path | None = None) -> UiSnapshot:
    """Extract visible interactive controls from the foreground Windows window.

    Runs inside Microsoft-signed powershell.exe to avoid Smart App Control blocks
    triggered by unsigned compiled helper executables.
    """
    del cache_dir
    if sys.platform != "win32":
        raise LocalSkydiveError("UI Automation bridge requires Windows.")
    script_path = _find_helper_script()
    completed = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
            "-MaxControls",
            str(max_controls),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=12,
        check=False,
    )
    if completed.returncode != 0:
        raise LocalSkydiveError(f"uia_helper.ps1 failed: {completed.stderr.strip()}")
    try:
        raw_payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise LocalSkydiveError(f"uia_helper.ps1 returned invalid JSON: {exc}") from exc
    return UiSnapshot.model_validate(raw_payload)


def format_controls_for_prompt(snapshot: UiSnapshot) -> str:
    """Render a compact token-efficient text list for the Tier 2 LLM."""
    lines = [
        f"Window: {snapshot.window_title or '(untitled)'} ({snapshot.process_name or 'unknown'})",
        "Controls:",
    ]
    for control in snapshot.controls:
        if control.is_password:
            lines.append(f"[{control.ref}] {control.control_type} (password field, do not read)")
            continue
        state = "enabled" if control.is_enabled else "disabled"
        label = control.name or "(unnamed)"
        lines.append(f'[{control.ref}] {control.control_type} "{label}" ({state})')
    return "\n".join(lines)
