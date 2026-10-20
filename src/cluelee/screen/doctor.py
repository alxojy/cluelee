"""`cluelee doctor` checks for screen context."""

from __future__ import annotations

from cluelee.core.types import DoctorCheck
from cluelee.screen.capture import has_permission


def check_screen_recording() -> tuple[bool, str]:
    if has_permission():
        return True, "Screen Recording permission granted"
    return False, "Screen Recording not granted: System Settings > Privacy & Security"


CHECKS = [DoctorCheck("screen recording", check_screen_recording)]
