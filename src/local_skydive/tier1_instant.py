"""Tier 1 deterministic instant engine (0 LLM calls, < 50 ms, 100% offline)."""

from __future__ import annotations

from pathlib import Path
import re

from local_skydive.models import ActionKind, PlannedAction

FOLDER_ALIASES: dict[str, Path] = {
    "downloads": Path.home() / "Downloads",
    "documents": Path.home() / "Documents",
    "desktop": Path.home() / "Desktop",
    "pictures": Path.home() / "Pictures",
    "music": Path.home() / "Music",
    "videos": Path.home() / "Videos",
}

SITE_ALIASES: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
}

EXACT_HOTKEYS: dict[str, tuple[str, ...]] = {
    "copy": ("ctrl", "c"),
    "paste": ("ctrl", "v"),
    "cut": ("ctrl", "x"),
    "undo": ("ctrl", "z"),
    "redo": ("ctrl", "y"),
    "select all": ("ctrl", "a"),
    "save": ("ctrl", "s"),
    "new tab": ("ctrl", "t"),
    "close tab": ("ctrl", "w"),
    "refresh": ("ctrl", "r"),
    "find": ("ctrl", "f"),
    "show desktop": ("win", "d"),
}


def parse_instant_command(command: str) -> PlannedAction | None:
    """Parse a natural command into a Tier 1 action, or None to escalate."""
    normalized = " ".join(command.strip().lower().split())
    if not normalized:
        return None
    for parser in (
        _parse_audio_and_media,
        _parse_window_command,
        _parse_scroll_or_hotkey,
        _parse_organize_command,
        _parse_open_command,
        _parse_type_command,
    ):
        action = parser(normalized, command.strip())
        if action is not None:
            return action
    return None


def _parse_audio_and_media(text: str, _raw: str) -> PlannedAction | None:
    if re.search(r"\b(mute|unmute)\b", text):
        return PlannedAction(kind=ActionKind.VOLUME_MUTE, reason="Toggle mute.")
    if re.search(r"\b(volume up|louder|increase volume|sound up)\b", text):
        return PlannedAction(kind=ActionKind.VOLUME_UP, amount=5, reason="Increase volume.")
    if re.search(r"\b(volume down|quieter|decrease volume|sound down|lower volume)\b", text):
        return PlannedAction(kind=ActionKind.VOLUME_DOWN, amount=5, reason="Decrease volume.")
    if re.search(r"\b(play|pause|resume)\s*(music|media|song|video)?$", text):
        return PlannedAction(kind=ActionKind.MEDIA_PLAY_PAUSE, reason="Toggle media playback.")
    if re.search(r"\b(next track|next song|skip song)\b", text):
        return PlannedAction(kind=ActionKind.MEDIA_NEXT, reason="Next track.")
    if re.search(r"\b(previous track|previous song|prev song)\b", text):
        return PlannedAction(kind=ActionKind.MEDIA_PREV, reason="Previous track.")
    return None


def _parse_window_command(text: str, _raw: str) -> PlannedAction | None:
    mapping: tuple[tuple[str, ActionKind, str], ...] = (
        (r"\bminimize\b", ActionKind.WINDOW_MINIMIZE, "Minimize active window."),
        (r"\bmaximize\b", ActionKind.WINDOW_MAXIMIZE, "Maximize active window."),
        (r"\bsnap left|move window left\b", ActionKind.WINDOW_SNAP_LEFT, "Snap window left."),
        (r"\bsnap right|move window right\b", ActionKind.WINDOW_SNAP_RIGHT, "Snap window right."),
        (r"\bclose window|close app\b", ActionKind.WINDOW_CLOSE, "Close active window."),
        (r"\bswitch window|next window|alt tab\b", ActionKind.SWITCH_WINDOW, "Switch window."),
    )
    for pattern, kind, reason in mapping:
        if re.search(pattern, text):
            return PlannedAction(kind=kind, reason=reason)
    return None


def _parse_scroll_or_hotkey(text: str, _raw: str) -> PlannedAction | None:
    if re.search(r"\bscroll down\b", text):
        return PlannedAction(kind=ActionKind.SCROLL, amount=-480, reason="Scroll down.")
    if re.search(r"\bscroll up\b", text):
        return PlannedAction(kind=ActionKind.SCROLL, amount=480, reason="Scroll up.")
    cleaned = re.sub(r"^(press|hit)\s+", "", text)
    if cleaned in EXACT_HOTKEYS:
        return PlannedAction(
            kind=ActionKind.PRESS_HOTKEY,
            keys=EXACT_HOTKEYS[cleaned],
            reason=f"Run shortcut {cleaned}.",
        )
    return None


def _parse_organize_command(text: str, _raw: str) -> PlannedAction | None:
    if re.search(r"\b(organize|clean up|sort)\s+(my\s+)?downloads\b", text):
        return PlannedAction(
            kind=ActionKind.ORGANIZE_DOWNLOADS,
            target=str(Path.home() / "Downloads"),
            reason="Sort top-level Downloads files by type.",
        )
    return None


def _parse_open_command(text: str, _raw: str) -> PlannedAction | None:
    match = re.match(r"^(?:open|launch|start)\s+(.+)$", text)
    if not match:
        return None
    target = match.group(1).strip().strip(".")
    if target.startswith(("http://", "https://")):
        return PlannedAction(kind=ActionKind.OPEN_URL, target=target, reason="Open URL.")
    if target in SITE_ALIASES:
        return PlannedAction(kind=ActionKind.OPEN_URL, target=SITE_ALIASES[target], reason=f"Open {target}.")
    folder_key = target.replace("folder", "").strip()
    if folder_key in FOLDER_ALIASES:
        return PlannedAction(
            kind=ActionKind.OPEN_FOLDER,
            target=str(FOLDER_ALIASES[folder_key]),
            reason=f"Open {folder_key} folder.",
        )
    if re.match(r"^[a-z0-9.-]+\.(com|org|net|io|dev|ai)$", target):
        return PlannedAction(kind=ActionKind.OPEN_URL, target=f"https://{target}", reason=f"Open {target}.")
    return PlannedAction(kind=ActionKind.LAUNCH_APP, target=target, reason=f"Launch app '{target}'.")


def _parse_type_command(text: str, raw: str) -> PlannedAction | None:
    match = re.match(r"^(?:type|write)\s+(.+)$", raw.strip(), flags=re.IGNORECASE)
    if not match or re.search(r"\b(in|into)\s+(the\s+)?", text):
        return None
    typed_text = match.group(1).strip().strip("\"'")
    if not typed_text:
        return None
    return PlannedAction(kind=ActionKind.TYPE_TEXT, text=typed_text, reason="Type literal text.")
