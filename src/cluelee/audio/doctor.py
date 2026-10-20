"""`cluelee doctor` checks for audio capture permissions (never triggers a prompt)."""

from __future__ import annotations

from cluelee.audio import permissions
from cluelee.core.types import DoctorCheck


def check_screen_recording() -> tuple[bool, str]:
    if permissions.screen_recording_granted():
        return True, "granted"
    return False, permissions.SCREEN_RECORDING_MESSAGE


def check_microphone() -> tuple[bool, str]:
    status = permissions.microphone_status()
    if status == permissions.AUTHORIZED:
        return True, "granted"
    if status == permissions.NOT_DETERMINED:
        return False, "not requested yet; it will be asked on first capture. " + (
            permissions.MICROPHONE_MESSAGE
        )
    return False, permissions.MICROPHONE_MESSAGE


CHECKS: list[DoctorCheck] = [
    DoctorCheck("screen recording (system audio)", check_screen_recording),
    DoctorCheck("microphone", check_microphone),
]
