"""Unit tests for the Tier 1 deterministic instant engine."""

from __future__ import annotations

from local_skydive.models import ActionKind
from local_skydive.tier1_instant import parse_instant_command


def test_should_launch_app_when_user_says_open_notepad() -> None:
    action = parse_instant_command("open Notepad")
    assert action is not None
    assert action.kind == ActionKind.LAUNCH_APP
    assert action.target == "notepad"


def test_should_open_site_alias_when_user_says_open_youtube() -> None:
    action = parse_instant_command("launch youtube")
    assert action is not None
    assert action.kind == ActionKind.OPEN_URL
    assert action.target == "https://www.youtube.com"


def test_should_increase_volume_when_user_says_volume_up() -> None:
    action = parse_instant_command("volume up")
    assert action is not None
    assert action.kind == ActionKind.VOLUME_UP
    assert action.amount == 5


def test_should_map_hotkey_when_user_says_new_tab() -> None:
    action = parse_instant_command("new tab")
    assert action is not None
    assert action.kind == ActionKind.PRESS_HOTKEY
    assert action.keys == ("ctrl", "t")


def test_should_parse_literal_type_command() -> None:
    action = parse_instant_command('type "hello world"')
    assert action is not None
    assert action.kind == ActionKind.TYPE_TEXT
    assert action.text == "hello world"


def test_should_escalate_targeted_typing_to_tier2() -> None:
    action = parse_instant_command("type hello in the search box")
    assert action is None


def test_should_escalate_ambiguous_click_to_tier2() -> None:
    action = parse_instant_command("click the blue Save button")
    assert action is None


def test_should_parse_organize_downloads() -> None:
    action = parse_instant_command("sort my downloads")
    assert action is not None
    assert action.kind == ActionKind.ORGANIZE_DOWNLOADS
