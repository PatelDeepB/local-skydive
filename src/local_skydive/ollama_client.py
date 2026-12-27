"""Loopback HTTP client for Ollama with strict JSON output and think disabled."""

from __future__ import annotations

import json
from typing import Any

import httpx

from local_skydive.models import ModelBackendError


class OllamaClient:
    """Minimal, strictly typed client for local Ollama inference."""

    def __init__(self, base_url: str, timeout_sec: float = 60.0, num_ctx: int = 4096) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_sec = timeout_sec
        self._num_ctx = num_ctx

    def is_reachable(self) -> bool:
        """Return True if the Ollama API responds on localhost."""
        try:
            with httpx.Client(timeout=2.5) as client:
                response = client.get(f"{self._base_url}/api/tags")
                return response.status_code == 200
        except httpx.HTTPError:
            return False

    def list_models(self) -> list[str]:
        """Return locally installed Ollama model tags."""
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self._base_url}/api/tags")
                response.raise_for_status()
                data = response.json()
                return [item["name"] for item in data.get("models", []) if "name" in item]
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise ModelBackendError(f"Failed to list Ollama models: {exc}") from exc

    def chat_json(
        self,
        model: str,
        messages: list[dict[str, Any]],
        json_schema: dict[str, Any],
    ) -> dict[str, Any]:
        """Call /api/chat with think disabled and schema-constrained JSON output."""
        payload: dict[str, Any] = {
            "model": model,
            "stream": False,
            "think": False,
            "format": json_schema,
            "options": {
                "num_ctx": self._num_ctx,
                "temperature": 0,
            },
            "messages": messages,
        }
        try:
            with httpx.Client(timeout=self._timeout_sec) as client:
                response = client.post(f"{self._base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            raise ModelBackendError(f"Ollama request failed for '{model}': {exc}") from exc

        content = str(data.get("message", {}).get("content", "")).strip()
        if not content:
            raise ModelBackendError(f"Ollama model '{model}' returned an empty response.")
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ModelBackendError(f"Ollama model '{model}' returned invalid JSON: {content[:200]}") from exc
        if not isinstance(parsed, dict):
            raise ModelBackendError("Ollama JSON output must be an object.")
        return parsed
