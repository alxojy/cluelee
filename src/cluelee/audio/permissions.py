"""macOS permission preflight for audio capture.

Screen Recording (ScreenCaptureKit, system audio): `CGPreflightScreenCaptureAccess()`.
Microphone: `AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeAudio)`.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

# AVAuthorizationStatus values
NOT_DETERMINED, RESTRICTED, DENIED, AUTHORIZED = 0, 1, 2, 3

SCREEN_RECORDING_MESSAGE = (
    "Screen Recording permission is not granted, so system audio is unavailable. Grant it in "
    "System Settings > Privacy & Security > Screen Recording for your terminal/app, then "
    "restart it."
)
MICROPHONE_MESSAGE = (
    "Microphone permission is not granted, so microphone audio is unavailable. Grant it in "
    "System Settings > Privacy & Security > Microphone for your terminal/app, then restart "
    "it (or set audio.mic_enabled = false)."
)


class CapturePermissionError(RuntimeError):
    """A required macOS permission is missing; `permission` names it."""

    def __init__(self, permission: str, message: str) -> None:
        super().__init__(message)
        self.permission = permission


def screen_recording_granted() -> bool:
    from Quartz import CGPreflightScreenCaptureAccess

    return bool(CGPreflightScreenCaptureAccess())


def microphone_status() -> int:
    from AVFoundation import AVCaptureDevice, AVMediaTypeAudio

    return int(AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeAudio))


def request_microphone(timeout: float = 60.0) -> bool:
    """Trigger the system prompt and wait for the answer."""
    from AVFoundation import AVCaptureDevice, AVMediaTypeAudio

    done = threading.Event()
    result: list[bool] = []

    def handler(granted: bool) -> None:
        result.append(bool(granted))
        done.set()

    AVCaptureDevice.requestAccessForMediaType_completionHandler_(AVMediaTypeAudio, handler)
    done.wait(timeout)
    return bool(result and result[0])


def require_screen_recording(check: Callable[[], bool] = screen_recording_granted) -> None:
    if not check():
        raise CapturePermissionError("Screen Recording", SCREEN_RECORDING_MESSAGE)


def require_microphone(
    status: Callable[[], int] = microphone_status,
    request: Callable[[], bool] = request_microphone,
) -> None:
    current = status()
    if current == AUTHORIZED:
        return
    if current == NOT_DETERMINED and request():
        return
    raise CapturePermissionError("Microphone", MICROPHONE_MESSAGE)
