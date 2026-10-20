"""Accessibility permission detection (needed for an event-modifying CGEventTap)."""

from __future__ import annotations

import ctypes

ACCESSIBILITY_MESSAGE = (
    "Accessibility permission is required to intercept hotkeys. Open System Settings > "
    "Privacy & Security > Accessibility, enable your terminal (or Cluelee), then restart it."
)

_FRAMEWORK = "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"


def accessibility_trusted() -> bool:
    """Check without prompting (prompting is left to onboarding in assistant-flow).

    AXIsProcessTrusted is AXIsProcessTrustedWithOptions with kAXTrustedCheckOptionPrompt
    false; it is loaded via ctypes because PyObjC's ApplicationServices binding is not a
    project dependency.
    """
    lib = ctypes.CDLL(_FRAMEWORK)
    lib.AXIsProcessTrusted.restype = ctypes.c_bool
    return bool(lib.AXIsProcessTrusted())
