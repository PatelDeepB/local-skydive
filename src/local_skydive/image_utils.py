"""Fast screenshot capture, cropping, and aspect-preserving resize utilities."""

from __future__ import annotations

import base64
import io

from PIL import Image, ImageGrab
from pydantic import BaseModel, ConfigDict

from local_skydive.models import LocalSkydiveError, Rect


class EncodedScreenshot(BaseModel):
    """Compact encoded image paired with its original screen coordinate rectangle."""

    model_config = ConfigDict(frozen=True)

    region: Rect
    width_px: int
    height_px: int
    base64_jpeg: str
    byte_size: int

    @property
    def data_url(self) -> str:
        """Return a data URL compatible with OpenAI-style vision APIs."""
        return f"data:image/jpeg;base64,{self.base64_jpeg}"


def encode_pil_image(
    image: Image.Image,
    region: Rect,
    max_edge_px: int = 640,
    jpeg_quality: int = 70,
) -> EncodedScreenshot:
    """Downscale an image to max_edge_px and encode it as compact RGB JPEG."""
    working = image.convert("RGB")
    orig_w, orig_h = working.size
    longest = max(orig_w, orig_h)
    if longest > max_edge_px:
        scale = max_edge_px / float(longest)
        new_size = (max(1, int(round(orig_w * scale))), max(1, int(round(orig_h * scale))))
        working = working.resize(new_size, Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    working.save(buffer, format="JPEG", quality=jpeg_quality, optimize=True)
    raw_bytes = buffer.getvalue()
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    return EncodedScreenshot(
        region=region,
        width_px=working.size[0],
        height_px=working.size[1],
        base64_jpeg=encoded,
        byte_size=len(raw_bytes),
    )


def capture_region_jpeg(
    window_rect: Rect | None = None,
    max_edge_px: int = 640,
    jpeg_quality: int = 70,
) -> EncodedScreenshot:
    """Capture the active window region (or primary display) as a compact JPEG."""
    try:
        if window_rect and window_rect.width >= 64 and window_rect.height >= 64:
            bbox = (
                window_rect.left,
                window_rect.top,
                window_rect.left + window_rect.width,
                window_rect.top + window_rect.height,
            )
            shot = ImageGrab.grab(bbox=bbox)
            region = window_rect
        else:
            shot = ImageGrab.grab()
            region = Rect(left=0, top=0, width=shot.size[0], height=shot.size[1])
    except Exception as exc:
        raise LocalSkydiveError(f"Screen capture failed: {exc}") from exc
    return encode_pil_image(shot, region=region, max_edge_px=max_edge_px, jpeg_quality=jpeg_quality)


def map_normalized_point(norm_x: int, norm_y: int, region: Rect) -> tuple[int, int]:
    """Map normalized [0..1000] model coordinates back into absolute screen pixels."""
    clamped_x = max(0, min(1000, norm_x))
    clamped_y = max(0, min(1000, norm_y))
    abs_x = region.left + int(round((clamped_x / 1000.0) * max(1, region.width - 1)))
    abs_y = region.top + int(round((clamped_y / 1000.0) * max(1, region.height - 1)))
    return (abs_x, abs_y)
