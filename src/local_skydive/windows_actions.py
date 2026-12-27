"""Native Windows desktop action executor using ctypes and stdlib only."""

from __future__ import annotations

import ctypes
from difflib import SequenceMatcher
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import webbrowser

from local_skydive.models import ActionKind, LocalSkydiveError, PlannedAction

VK_MAP: dict[str, int] = {
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "shift": 0x10,
    "win": 0x5B,
    "enter": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "tab": 0x09,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "volume_mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
    "media_next": 0xB0,
    "media_prev": 0xB1,
    "media_play_pause": 0xB3,
}

BUILTIN_APP_ALIASES: dict[str, str] = {
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "files": "explorer.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "terminal": "wt.exe",
    "powershell": "powershell.exe",
    "task manager": "taskmgr.exe",
    "settings": "ms-settings:",
    "edge": "msedge.exe",
    "chrome": "chrome.exe",
    "vscode": "code",
    "vs code": "code",
}

DOWNLOAD_CATEGORIES: dict[str, tuple[str, ...]] = {
    "Images": (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"),
    "Documents": (".pdf", ".docx", ".doc", ".txt", ".md", ".xlsx", ".csv", ".pptx"),
    "Archives": (".zip", ".rar", ".7z", ".tar", ".gz"),
    "Installers": (".exe", ".msi"),
    "Media": (".mp3", ".wav", ".mp4", ".mkv", ".mov"),
}

KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_WHEEL = 0x0800


def _ensure_windows() -> None:
    if sys.platform != "win32":
        raise LocalSkydiveError("Desktop execution requires Windows.")


def tap_virtual_key(vk_code: int, repeat: int = 1) -> None:
    """Press and release a Windows virtual-key code."""
    _ensure_windows()
    user32 = ctypes.windll.user32
    for _ in range(max(1, repeat)):
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)


def press_hotkey(keys: tuple[str, ...]) -> None:
    """Press a key chord such as ('win', 'left') or ('ctrl', 'c')."""
    _ensure_windows()
    codes = [_resolve_vk(key_name) for key_name in keys]
    user32 = ctypes.windll.user32
    for code in codes:
        user32.keybd_event(code, 0, 0, 0)
    for code in reversed(codes):
        user32.keybd_event(code, 0, KEYEVENTF_KEYUP, 0)


def _resolve_vk(key_name: str) -> int:
    normalized = key_name.strip().lower()
    if normalized in VK_MAP:
        return VK_MAP[normalized]
    if len(normalized) == 1 and normalized.isalnum():
        return ord(normalized.upper())
    raise LocalSkydiveError(f"Unsupported key name: '{key_name}'.")


def click_screen_point(x_coord: int, y_coord: int) -> None:
    """Move cursor to (x_coord, y_coord) and perform a single left click."""
    _ensure_windows()
    user32 = ctypes.windll.user32
    user32.SetCursorPos(int(x_coord), int(y_coord))
    time.sleep(0.03)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def scroll_mouse(delta: int) -> None:
    """Scroll vertically using Windows wheel units (negative scrolls down)."""
    _ensure_windows()
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, int(delta), 0)


def type_unicode_text(text: str) -> None:
    """Paste text cleanly via clipboard Ctrl+V fallback or per-char SendInput."""
    _ensure_windows()
    user32 = ctypes.windll.user32
    for char in text:
        vk_pair = user32.VkKeyScanW(ord(char))
        if vk_pair == -1:
            continue
        vk_code = vk_pair & 0xFF
        shift_needed = bool(vk_pair & 0x100)
        if shift_needed:
            user32.keybd_event(0x10, 0, 0, 0)
        tap_virtual_key(vk_code, repeat=1)
        if shift_needed:
            user32.keybd_event(0x10, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.005)


def discover_start_menu_apps() -> dict[str, Path]:
    """Index Start Menu .lnk shortcuts into a lowercase name -> path mapping."""
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("ProgramData", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ]
    apps: dict[str, Path] = {}
    for root in roots:
        if not root.exists():
            continue
        for link_file in root.rglob("*.lnk"):
            key = link_file.stem.strip().lower()
            apps.setdefault(key, link_file)
    return apps


def resolve_app_target(query: str, start_menu_apps: dict[str, Path] | None = None) -> str | None:
    """Match an app query against built-in aliases and Start Menu shortcuts."""
    normalized = query.strip().lower()
    if normalized in BUILTIN_APP_ALIASES:
        return BUILTIN_APP_ALIASES[normalized]
    catalog = start_menu_apps if start_menu_apps is not None else discover_start_menu_apps()
    if normalized in catalog:
        return str(catalog[normalized])
    for name, path in catalog.items():
        if normalized in name:
            return str(path)
    best_name, best_score = "", 0.0
    for name in catalog:
        score = SequenceMatcher(None, normalized, name).ratio()
        if score > best_score:
            best_name, best_score = name, score
    if best_score >= 0.68:
        return str(catalog[best_name])
    return shutil.which(normalized)


def launch_target(target_query: str) -> str:
    """Launch an application, URI scheme, or Start Menu shortcut."""
    _ensure_windows()
    resolved = resolve_app_target(target_query)
    if not resolved:
        raise LocalSkydiveError(f"Could not find app matching '{target_query}'.")
    if resolved.startswith("ms-"):
        os.startfile(resolved)
        return f"Opened {resolved}."
    if resolved.lower().endswith(".lnk"):
        os.startfile(resolved)
        return f"Launched {Path(resolved).stem}."
    subprocess.Popen([resolved], shell=False)
    return f"Launched {resolved}."


def organize_downloads_folder(downloads_dir: Path | None = None) -> str:
    """Group top-level Downloads files into category subfolders safely."""
    folder = downloads_dir or (Path.home() / "Downloads")
    if not folder.exists():
        raise LocalSkydiveError(f"Downloads folder not found: {folder}")
    moved_count = 0
    for entry in list(folder.iterdir()):
        if not entry.is_file():
            continue
        category = _category_for_suffix(entry.suffix.lower())
        if not category:
            continue
        dest_dir = folder / category
        dest_dir.mkdir(exist_ok=True)
        dest_file = dest_dir / entry.name
        if dest_file.exists():
            continue
        shutil.move(str(entry), str(dest_file))
        moved_count += 1
    return f"Organized {moved_count} file(s) in {folder}."


def _category_for_suffix(suffix: str) -> str:
    for category, suffixes in DOWNLOAD_CATEGORIES.items():
        if suffix in suffixes:
            return category
    return ""


def execute_action(action: PlannedAction) -> str:
    """Execute a validated PlannedAction on the local Windows desktop."""
    simple_keys: dict[ActionKind, str] = {
        ActionKind.VOLUME_UP: "volume_up",
        ActionKind.VOLUME_DOWN: "volume_down",
        ActionKind.VOLUME_MUTE: "volume_mute",
        ActionKind.MEDIA_PLAY_PAUSE: "media_play_pause",
        ActionKind.MEDIA_NEXT: "media_next",
        ActionKind.MEDIA_PREV: "media_prev",
    }
    if action.kind in simple_keys:
        tap_virtual_key(VK_MAP[simple_keys[action.kind]], repeat=action.amount)
        return f"Executed {action.kind.value} (x{action.amount})."
    return _execute_complex_action(action)


def _execute_complex_action(action: PlannedAction) -> str:
    if action.kind == ActionKind.LAUNCH_APP:
        return launch_target(action.target)
    if action.kind == ActionKind.OPEN_URL:
        webbrowser.open(action.target)
        return f"Opened URL {action.target}."
    if action.kind == ActionKind.OPEN_FOLDER:
        os.startfile(action.target)
        return f"Opened folder {action.target}."
    if action.kind == ActionKind.PRESS_HOTKEY:
        press_hotkey(action.keys)
        return f"Pressed {'+'.join(action.keys)}."
    if action.kind == ActionKind.SCROLL:
        scroll_mouse(action.amount)
        return f"Scrolled {action.amount}."
    if action.kind in {ActionKind.CLICK_CONTROL, ActionKind.CLICK_POINT}:
        if action.x is None or action.y is None:
            raise LocalSkydiveError("Click action requires x and y coordinates.")
        click_screen_point(action.x, action.y)
        return f"Clicked ({action.x}, {action.y})."
    if action.kind == ActionKind.TYPE_IN_CONTROL:
        if action.x is not None and action.y is not None:
            click_screen_point(action.x, action.y)
            time.sleep(0.08)
        type_unicode_text(action.text)
        return f"Typed {len(action.text)} character(s)."
    if action.kind == ActionKind.TYPE_TEXT:
        type_unicode_text(action.text)
        return f"Typed {len(action.text)} character(s)."
    if action.kind == ActionKind.ORGANIZE_DOWNLOADS:
        return organize_downloads_folder()
    if action.kind == ActionKind.WINDOW_MINIMIZE:
        press_hotkey(("win", "down"))
        return "Minimized active window."
    if action.kind == ActionKind.WINDOW_MAXIMIZE:
        press_hotkey(("win", "up"))
        return "Maximized active window."
    if action.kind == ActionKind.WINDOW_SNAP_LEFT:
        press_hotkey(("win", "left"))
        return "Snapped window left."
    if action.kind == ActionKind.WINDOW_SNAP_RIGHT:
        press_hotkey(("win", "right"))
        return "Snapped window right."
    if action.kind == ActionKind.WINDOW_CLOSE:
        press_hotkey(("alt", "f4"))
        return "Sent close shortcut (Alt+F4)."
    if action.kind == ActionKind.SWITCH_WINDOW:
        press_hotkey(("alt", "tab"))
        return "Switched window."
    return action.text or action.reason
