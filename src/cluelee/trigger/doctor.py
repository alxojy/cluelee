"""`cluelee doctor` checks for the hotkey trigger."""

from __future__ import annotations

from cluelee.core.types import DoctorCheck
from cluelee.trigger import permissions


def check_accessibility() -> tuple[bool, str]:
    if permissions.accessibility_trusted():
        return True, "granted"
    return False, permissions.ACCESSIBILITY_MESSAGE


CHECKS: list[DoctorCheck] = [DoctorCheck("accessibility", check_accessibility)]
