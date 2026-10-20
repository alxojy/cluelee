import numpy as np
import pytest

from cluelee.audio import doctor, permissions
from cluelee.audio.capture import CaptureSource
from cluelee.audio.mic import MicSource
from cluelee.core.fakes import FakeAudioSource
from cluelee.core.types import AudioFrames


def test_screen_recording_error_message() -> None:
    with pytest.raises(permissions.CapturePermissionError) as e:
        permissions.require_screen_recording(lambda: False)
    msg = str(e.value)
    assert "Screen Recording" in msg and "System Settings" in msg and "system audio" in msg


def test_microphone_denied_error_message() -> None:
    with pytest.raises(permissions.CapturePermissionError, match="Microphone.*System Settings"):
        permissions.require_microphone(lambda: permissions.DENIED, lambda: False)


def test_microphone_prompts_when_undetermined() -> None:
    asked: list[bool] = []
    permissions.require_microphone(
        lambda: permissions.NOT_DETERMINED, lambda: asked.append(True) or True
    )
    assert asked == [True]


def test_mic_disabled_never_checks_permission_or_emits() -> None:
    def boom() -> None:
        raise AssertionError("permission must not be requested")

    got: list[AudioFrames] = []
    mic = MicSource(enabled=False, preflight=boom)
    mic.start(got.append)
    mic.stop()
    assert got == []


def test_missing_screen_recording_keeps_mic_running() -> None:
    errors: list[permissions.CapturePermissionError] = []

    class Denied:
        def start(self, on_frames) -> None:  # type: ignore[no-untyped-def]
            permissions.require_screen_recording(lambda: False)

        def stop(self) -> None: ...

    frame = AudioFrames(np.zeros(160, np.float32), "mic", 0.0)
    got: list[AudioFrames] = []
    mic = FakeAudioSource([frame])
    CaptureSource([Denied(), mic], errors.append).start(got.append)
    assert [e.permission for e in errors] == ["Screen Recording"] and mic.running


def test_all_sources_denied_raises() -> None:
    class Denied:
        def start(self, on_frames) -> None:  # type: ignore[no-untyped-def]
            permissions.require_screen_recording(lambda: False)

        def stop(self) -> None: ...

    with pytest.raises(permissions.CapturePermissionError):
        CaptureSource([Denied()]).start(lambda f: None)


def test_doctor_checks_with_mocked_preflight(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(permissions, "screen_recording_granted", lambda: False)
    monkeypatch.setattr(permissions, "microphone_status", lambda: permissions.AUTHORIZED)
    results = {c.name: c.run() for c in doctor.CHECKS}
    assert results["screen recording (system audio)"][0] is False
    assert "Screen Recording" in results["screen recording (system audio)"][1]
    assert results["microphone"] == (True, "granted")
    monkeypatch.setattr(permissions, "microphone_status", lambda: permissions.DENIED)
    assert doctor.check_microphone()[0] is False
