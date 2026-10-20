"""Vision gating and image preparation."""

from __future__ import annotations

import base64
from typing import Literal

import litellm
import Quartz

from cluelee.core.types import ScreenImage

MAX_EDGE_PX = 1568
NO_VISION_WARNING = "screenshot ignored: model has no vision"


def model_accepts_images(model: str, override: Literal["auto", "on", "off"]) -> bool:
    if override == "on":
        return True
    if override == "off":
        return False
    try:
        return bool(litellm.supports_vision(model))
    except Exception:  # unknown model strings raise in some LiteLLM versions
        return False


def resize_jpeg(image: ScreenImage, max_edge: int = MAX_EDGE_PX) -> bytes:
    """Return JPEG bytes whose long edge is at most `max_edge` px."""
    if max(image.width, image.height) <= max_edge:
        return image.image
    data = Quartz.CFDataCreate(None, image.image, len(image.image))
    source = Quartz.CGImageSourceCreateWithData(data, None)
    thumb = Quartz.CGImageSourceCreateThumbnailAtIndex(
        source,
        0,
        {
            Quartz.kCGImageSourceCreateThumbnailFromImageAlways: True,
            Quartz.kCGImageSourceCreateThumbnailWithTransform: True,
            Quartz.kCGImageSourceThumbnailMaxPixelSize: max_edge,
        },
    )
    if thumb is None:
        return image.image
    out = Quartz.CFDataCreateMutable(None, 0)
    dest = Quartz.CGImageDestinationCreateWithData(out, "public.jpeg", 1, None)
    Quartz.CGImageDestinationAddImage(
        dest, thumb, {Quartz.kCGImageDestinationLossyCompressionQuality: 0.8}
    )
    Quartz.CGImageDestinationFinalize(dest)
    return bytes(out)


def image_data_url(image: ScreenImage) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(resize_jpeg(image)).decode("ascii")
