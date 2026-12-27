"""Configuration and free-model guardrails for Local Skydive."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

DEFAULT_LOCAL_MODEL = "qwen3.5:2b"
DEFAULT_ULTRAFAST_MODEL = "qwen3.5:0.8b"
DEFAULT_ACCURATE_MODEL = "qwen3.5:4b"
DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_GEMINI_FREE_MODEL = "gemini-3.8-flash"

BLOCKED_PAID_MODEL_PATTERNS: tuple[str, ...] = (
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-4-argon",
    "gpt-6",
    "gpt-5",
    "gpt-4",
    "claude-",
    "amazon/nova",
    "o3-",
    "o4-",
)

SENSITIVE_WINDOW_KEYWORDS: tuple[str, ...] = (
    "1password",
    "bitwarden",
    "keepass",
    "lastpass",
    "dashlane",
    "credential manager",
    "windows security",
    "keychain",
    "bank",
    "wallet",
)


class AppSettings(BaseModel):
    """Runtime settings with safe, free, Qwen 3.5 defaults."""

    model_config = ConfigDict(frozen=True)

    ollama_base_url: str = Field(default=DEFAULT_OLLAMA_BASE_URL)
    text_model: str = Field(default=DEFAULT_LOCAL_MODEL)
    vision_model: str = Field(default=DEFAULT_LOCAL_MODEL)
    request_timeout_sec: float = Field(default=60.0, gt=0.0)
    ollama_num_ctx: int = Field(default=4096, ge=1024, le=16384)
    vision_max_edge_px: int = Field(default=640, ge=320, le=1280)
    vision_jpeg_quality: int = Field(default=70, ge=40, le=95)
    dry_run: bool = Field(default=False)
    confirm_risky_actions: bool = Field(default=True)
    confirm_all_clicks: bool = Field(default=False)
    free_only_guardrail: bool = Field(default=True)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default=DEFAULT_GEMINI_FREE_MODEL)
    llama_server_path: str = Field(default="")
    cache_dir: Path = Field(default_factory=lambda: Path.home() / ".local-skydive")


def _detect_opensky_llama_server() -> str:
    """Locate an already-installed Opensky llama-server.exe if present."""
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if not local_app_data:
        return ""
    candidate = Path(local_app_data) / "Programs" / "opensky" / "resources" / "llama" / "llama-server.exe"
    return str(candidate) if candidate.is_file() else ""


def load_settings() -> AppSettings:
    """Load settings from environment variables without storing secrets in code."""
    return AppSettings(
        ollama_base_url=os.environ.get("LOCAL_SKYDIVE_OLLAMA_URL", DEFAULT_OLLAMA_BASE_URL).rstrip("/"),
        text_model=os.environ.get("LOCAL_SKYDIVE_TEXT_MODEL", DEFAULT_LOCAL_MODEL),
        vision_model=os.environ.get("LOCAL_SKYDIVE_VISION_MODEL", DEFAULT_LOCAL_MODEL),
        dry_run=os.environ.get("LOCAL_SKYDIVE_DRY_RUN", "").lower() in {"1", "true", "yes"},
        gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip(),
        gemini_model=os.environ.get("LOCAL_SKYDIVE_GEMINI_MODEL", DEFAULT_GEMINI_FREE_MODEL),
        llama_server_path=os.environ.get("LOCAL_SKYDIVE_LLAMA_SERVER", _detect_opensky_llama_server()),
    )
