"""Guided macOS permission onboarding.

Permission steps are derived from the config (only what the enabled features need). A small
normal window walks through the missing ones one at a time, polling until each is granted.
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from cluelee.audio import permissions as audio_permissions
from cluelee.config import Settings
from cluelee.trigger import permissions as trigger_permissions

POLL_SECONDS = 1.0
PRIVACY_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_"


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    why: str
    settings_url: str
    granted: Callable[[], bool]
    request: Callable[[], None]
    needs_relaunch: bool = False


def _request_microphone() -> None:
    from AVFoundation import AVCaptureDevice, AVMediaTypeAudio

    AVCaptureDevice.requestAccessForMediaType_completionHandler_(AVMediaTypeAudio, lambda ok: None)


def _request_screen_recording() -> None:
    from Quartz import CGRequestScreenCaptureAccess

    CGRequestScreenCaptureAccess()


def _request_accessibility() -> None:
    """AXIsProcessTrustedWithOptions(prompt=True), via ctypes (no ApplicationServices binding)."""
    import objc
    from Foundation import NSDictionary

    lib = ctypes.CDLL(trigger_permissions._FRAMEWORK)
    options = NSDictionary.dictionaryWithObject_forKey_(True, "AXTrustedCheckOptionPrompt")
    lib.AXIsProcessTrustedWithOptions.argtypes = [ctypes.c_void_p]
    lib.AXIsProcessTrustedWithOptions.restype = ctypes.c_bool
    lib.AXIsProcessTrustedWithOptions(ctypes.c_void_p(objc.pyobjc_id(options)))


MICROPHONE = Step(
    "microphone",
    "Microphone",
    "Cluelee listens to your microphone so the transcript knows what you said.",
    PRIVACY_URL + "Microphone",
    lambda: audio_permissions.microphone_status() == audio_permissions.AUTHORIZED,
    _request_microphone,
)
SCREEN_RECORDING = Step(
    "screen_recording",
    "Screen Recording",
    "Cluelee captures the other participants' audio and (optionally) your screen as context. "
    "macOS only applies this permission after a relaunch.",
    PRIVACY_URL + "ScreenCapture",
    audio_permissions.screen_recording_granted,
    _request_screen_recording,
    needs_relaunch=True,
)
ACCESSIBILITY = Step(
    "accessibility",
    "Accessibility",
    "Cluelee watches for the brightness keys (and fallback shortcuts) that trigger an answer.",
    PRIVACY_URL + "Accessibility",
    trigger_permissions.accessibility_trusted,
    _request_accessibility,
)


def required_steps(settings: Settings) -> list[Step]:
    """Only the permissions the current config needs, in the order they are requested."""
    steps: list[Step] = []
    if settings.audio.mic_enabled:
        steps.append(MICROPHONE)
    if settings.audio.system_enabled or settings.screen.mode != "off":
        steps.append(SCREEN_RECORDING)
    steps.append(ACCESSIBILITY)
    return steps


def missing_steps(settings: Settings) -> list[Step]:
    return [s for s in required_steps(settings) if not s.granted()]


class Onboarding:
    """UI-independent progress through the missing steps."""

    def __init__(self, steps: list[Step]) -> None:
        self._steps = list(steps)

    @property
    def current(self) -> Step | None:
        return self._steps[0] if self._steps else None

    def poll(self) -> Step | None:
        """Drop every leading step that is now granted; return the step still pending."""
        while self._steps and self._steps[0].granted():
            self._steps.pop(0)
        return self.current


def show_onboarding(
    steps: list[Step], on_done: Callable[[], None], relaunch: Callable[[], None]
) -> Any:
    """Open the onboarding window (main thread); calls `on_done` once everything is granted."""
    import objc
    from AppKit import (
        NSBackingStoreBuffered,
        NSButton,
        NSTextField,
        NSWindow,
        NSWindowStyleMaskClosable,
        NSWindowStyleMaskTitled,
        NSWorkspace,
    )
    from Foundation import NSURL, NSMakeRect, NSObject, NSTimer

    progress = Onboarding(steps)

    class Controller(NSObject):  # type: ignore[misc]
        def init(self) -> Any:
            self = objc.super(Controller, self).init()
            self.window: Any = None
            self.title_label: Any = None
            self.body_label: Any = None
            self.grant_button: Any = None
            self.relaunch_button: Any = None
            return self

        def render(self) -> None:
            step = progress.current
            if step is None:
                return
            self.title_label.setStringValue_(f"Cluelee needs {step.title} access")
            self.body_label.setStringValue_(step.why)
            self.relaunch_button.setHidden_(not step.needs_relaunch)

        def grant_(self, _sender: Any) -> None:
            step = progress.current
            if step is None:
                return
            step.request()
            NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(step.settings_url))

        def relaunch_(self, _sender: Any) -> None:
            relaunch()

        def poll_(self, timer: Any) -> None:
            if progress.poll() is None:
                timer.invalidate()
                self.window.close()
                on_done()
            else:
                self.render()

    controller = Controller.alloc().init()
    window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        NSMakeRect(0, 0, 460, 190),
        NSWindowStyleMaskTitled | NSWindowStyleMaskClosable,
        NSBackingStoreBuffered,
        False,
    )
    window.setTitle_("Cluelee Setup")
    window.setReleasedWhenClosed_(False)
    content = window.contentView()

    def label(frame: tuple[int, int, int, int], bold: bool) -> Any:
        field = NSTextField.labelWithString_("")
        field.setFrame_(NSMakeRect(*frame))
        field.setSelectable_(False)
        if bold:
            from AppKit import NSFont

            field.setFont_(NSFont.boldSystemFontOfSize_(15))
        else:
            field.setLineBreakMode_(0)
            field.setPreferredMaxLayoutWidth_(420)
        return field

    def button(title: str, frame: tuple[int, int, int, int], action: str) -> Any:
        b = NSButton.buttonWithTitle_target_action_(title, controller, action)
        b.setFrame_(NSMakeRect(*frame))
        return b

    controller.title_label = label((20, 150, 420, 22), True)
    controller.body_label = label((20, 60, 420, 80), False)
    controller.grant_button = button("Grant access in System Settings", (20, 15, 240, 32), "grant:")
    controller.relaunch_button = button("Relaunch Cluelee", (280, 15, 160, 32), "relaunch:")
    for view in (
        controller.title_label,
        controller.body_label,
        controller.grant_button,
        controller.relaunch_button,
    ):
        content.addSubview_(view)
    controller.window = window
    controller.render()
    window.center()
    window.makeKeyAndOrderFront_(None)
    from AppKit import NSApplication

    NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
        POLL_SECONDS, controller, "poll:", None, True
    )
    return controller
