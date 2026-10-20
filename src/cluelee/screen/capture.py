"""On-demand capture of the display under the pointer via ScreenCaptureKit.

Needs the Screen Recording permission, detected with `CGPreflightScreenCaptureAccess()`.
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from cluelee.core.types import ScreenImage

SHAREABLE_CACHE_SECONDS = 5.0
JPEG_QUALITY = 0.8


@dataclass(frozen=True)
class DisplayInfo:
    """A display's id and frame in global coordinates (origin top-left, y down)."""

    display_id: int
    x: float
    y: float
    width: float
    height: float

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px < self.x + self.width and self.y <= py < self.y + self.height


def scaled_size(width: int, height: int, max_edge: int) -> tuple[int, int]:
    """Scale so the long edge is at most `max_edge`, preserving aspect ratio (never upscales)."""
    long_edge = max(width, height)
    if long_edge <= max_edge:
        return width, height
    factor = max_edge / long_edge
    return max(1, round(width * factor)), max(1, round(height * factor))


def pick_display(displays: list[DisplayInfo], px: float, py: float) -> DisplayInfo | None:
    """The display containing the point (top-left origin); falls back to the first display."""
    for display in displays:
        if display.contains(px, py):
            return display
    return displays[0] if displays else None


def has_permission() -> bool:
    from Quartz import CGPreflightScreenCaptureAccess

    return bool(CGPreflightScreenCaptureAccess())


def _pointer_top_left() -> tuple[float, float]:
    """Mouse location converted from AppKit (bottom-left origin) to display coordinates."""
    from AppKit import NSEvent
    from Quartz import CGDisplayBounds, CGMainDisplayID

    loc = NSEvent.mouseLocation()
    return float(loc.x), float(CGDisplayBounds(CGMainDisplayID()).size.height - loc.y)


def _encode_jpeg(cg_image: Any) -> bytes:
    from Foundation import NSMutableData
    from Quartz import (
        CGImageDestinationAddImage,
        CGImageDestinationCreateWithData,
        CGImageDestinationFinalize,
        kCGImageDestinationLossyCompressionQuality,
    )

    data = NSMutableData.data()
    dest = CGImageDestinationCreateWithData(data, "public.jpeg", 1, None)
    CGImageDestinationAddImage(
        dest, cg_image, {kCGImageDestinationLossyCompressionQuality: JPEG_QUALITY}
    )
    if not CGImageDestinationFinalize(dest):
        raise RuntimeError("JPEG encoding failed")
    return bytes(data)


class SCKScreenCapturer:
    """`ScreenCapturer` implementation; excludes this process's windows from the capture."""

    def __init__(
        self,
        max_edge_px: int = 1568,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_edge = max_edge_px
        self._clock = clock
        self._content: Any = None
        self._content_at = float("-inf")

    async def _shareable_content(self) -> Any:
        if self._content is not None and self._clock() - self._content_at < SHAREABLE_CACHE_SECONDS:
            return self._content
        from ScreenCaptureKit import SCShareableContent

        loop = asyncio.get_running_loop()
        fut: asyncio.Future[Any] = loop.create_future()

        def done(content: Any, error: Any) -> None:
            if error is not None or content is None:
                exc = RuntimeError(f"shareable content unavailable: {error}")
                loop.call_soon_threadsafe(fut.set_exception, exc)
            else:
                loop.call_soon_threadsafe(fut.set_result, content)

        SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
            True, True, done
        )
        self._content = await fut
        self._content_at = self._clock()
        return self._content

    async def capture(self) -> ScreenImage | None:
        if not has_permission():
            return None
        from ScreenCaptureKit import (
            SCContentFilter,
            SCScreenshotManager,
            SCStreamConfiguration,
        )

        content = await self._shareable_content()
        sc_displays = list(content.displays())
        infos = [
            DisplayInfo(
                int(d.displayID()),
                float(d.frame().origin.x),
                float(d.frame().origin.y),
                float(d.frame().size.width),
                float(d.frame().size.height),
            )
            for d in sc_displays
        ]
        px, py = _pointer_top_left()
        chosen = pick_display(infos, px, py)
        if chosen is None:
            return None
        display = sc_displays[infos.index(chosen)]
        ours = [a for a in content.applications() if a.processID() == os.getpid()]
        sc_filter = SCContentFilter.alloc().initWithDisplay_excludingApplications_exceptingWindows_(
            display, ours, []
        )
        # Size from the filter's pixel scale so scaling happens inside the capture.
        scale = float(sc_filter.pointPixelScale())
        width, height = scaled_size(
            round(chosen.width * scale), round(chosen.height * scale), self._max_edge
        )
        config = SCStreamConfiguration.alloc().init()
        config.setWidth_(width)
        config.setHeight_(height)

        loop = asyncio.get_running_loop()
        fut: asyncio.Future[Any] = loop.create_future()

        def done(image: Any, error: Any) -> None:
            if error is not None or image is None:
                exc = RuntimeError(f"capture failed: {error}")
                loop.call_soon_threadsafe(fut.set_exception, exc)
            else:
                loop.call_soon_threadsafe(fut.set_result, image)

        SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_(
            sc_filter, config, done
        )
        cg_image = await fut
        jpeg = await asyncio.to_thread(_encode_jpeg, cg_image)
        return ScreenImage(image=jpeg, width=width, height=height, display_id=chosen.display_id)
