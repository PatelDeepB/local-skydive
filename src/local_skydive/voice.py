"""Optional local offline speech-to-text using faster-whisper."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

from local_skydive.models import LocalSkydiveError

_cached_model: Any = None
_cached_model_name: str = ""


def is_voice_available() -> bool:
    """Return True when faster-whisper is installed locally."""
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


def _load_whisper_model(model_size: str) -> Any:
    global _cached_model, _cached_model_name
    if _cached_model is not None and _cached_model_name == model_size:
        return _cached_model
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise LocalSkydiveError(
            "Local voice requires faster-whisper. Install with: pip install .[voice]"
        ) from exc
    _cached_model = WhisperModel(model_size, device="cpu", compute_type="int8")
    _cached_model_name = model_size
    return _cached_model


def transcribe_audio_bytes(audio_bytes: bytes, suffix: str = ".webm", model_size: str = "base") -> str:
    """Transcribe recorded audio bytes locally without sending audio to any cloud."""
    if not audio_bytes:
        raise LocalSkydiveError("Audio payload is empty.")
    safe_suffix = suffix if suffix in {".webm", ".wav", ".ogg", ".mp3", ".m4a"} else ".webm"
    model = _load_whisper_model(model_size)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=safe_suffix, delete=False) as temp_file:
            temp_file.write(audio_bytes)
            temp_path = Path(temp_file.name)
        segments, _info = model.transcribe(str(temp_path), beam_size=1, vad_filter=True)
        transcript = " ".join(segment.text.strip() for segment in segments).strip()
        return transcript
    except LocalSkydiveError:
        raise
    except Exception as exc:
        raise LocalSkydiveError(f"Local Whisper transcription failed: {exc}") from exc
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink(missing_ok=True)
