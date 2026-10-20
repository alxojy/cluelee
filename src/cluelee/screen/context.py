"""`screen.mode` handling and degrade-once behaviour on top of a `ScreenCapturer`."""

from __future__ import annotations

import dataclasses
from collections.abc import Awaitable, Callable
from typing import Literal

from cluelee.core.ports import ScreenCapturer
from cluelee.core.types import ScreenImage
from cluelee.screen.capture import has_permission
from cluelee.screen.ocr import extract_text

Mode = Literal["off", "image", "ocr", "auto"]
UNAVAILABLE_MESSAGE = "screen context unavailable: grant Screen Recording"


def resolve_mode(mode: Mode, supports_vision: bool) -> Literal["off", "image", "ocr"]:
    if mode == "auto":
        return "image" if supports_vision else "ocr"
    return mode


def wants_image(model_accepts_images: bool, provider: str, prefer_text_for: list[str]) -> bool:
    """Whether `auto` mode may send an image: the model must accept images and the provider
    must not be one whose image requests are too slow (`screen.prefer_text_for`)."""
    return model_accepts_images and provider.lower() not in {p.lower() for p in prefer_text_for}


class ScreenContext:
    """Provides screen context per `screen.mode`.

    `ocr` mode returns an empty `image` with `ocr_text` set, so text-only models never
    receive pixels. A missing Screen Recording permission is reported once per session
    via `on_unavailable` and yields no context.
    """

    def __init__(
        self,
        capturer: ScreenCapturer,
        mode: Mode = "auto",
        *,
        preflight: Callable[[], bool] = has_permission,
        ocr: Callable[[bytes], Awaitable[str]] = extract_text,
        on_unavailable: Callable[[str], None] = lambda message: None,
    ) -> None:
        self._capturer = capturer
        self._mode = mode
        self._preflight = preflight
        self._ocr = ocr
        self._on_unavailable = on_unavailable
        self._reported = False

    async def get(self, supports_vision: bool) -> ScreenImage | None:
        mode = resolve_mode(self._mode, supports_vision)
        if mode == "off":
            return None
        if not self._preflight():
            if not self._reported:
                self._reported = True
                self._on_unavailable(UNAVAILABLE_MESSAGE)
            return None
        shot = await self._capturer.capture()
        if shot is None:
            return None
        if mode == "image":
            return shot
        text = await self._ocr(shot.image)
        return dataclasses.replace(shot, image=b"", ocr_text=text)
