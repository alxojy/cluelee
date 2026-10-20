from cluelee import onboarding
from cluelee.config import Settings


def keys(settings: Settings) -> list[str]:
    return [s.key for s in onboarding.required_steps(settings)]


def test_defaults_need_all_three():
    assert keys(Settings()) == ["microphone", "screen_recording", "accessibility"]


def test_mic_disabled_skips_microphone():
    assert keys(Settings(audio={"mic_enabled": False})) == ["screen_recording", "accessibility"]


def test_no_system_audio_and_no_screen_skips_screen_recording():
    s = Settings(audio={"system_enabled": False}, screen={"mode": "off"})
    assert keys(s) == ["microphone", "accessibility"]


def test_screen_mode_alone_requires_screen_recording():
    s = Settings(audio={"system_enabled": False, "mic_enabled": False}, screen={"mode": "ocr"})
    assert keys(s) == ["screen_recording", "accessibility"]


def test_missing_steps_filters_granted(monkeypatch):
    granted = {"microphone": True, "screen_recording": False, "accessibility": True}
    steps = [onboarding.Step(k, k, "", "", (lambda k=k: granted[k]), lambda: None) for k in granted]
    monkeypatch.setattr(onboarding, "required_steps", lambda settings: steps)
    assert [s.key for s in onboarding.missing_steps(Settings())] == ["screen_recording"]


def test_progress_advances_one_permission_at_a_time():
    state = {"a": False, "b": False}
    steps = [onboarding.Step(k, k, "", "", (lambda k=k: state[k]), lambda: None) for k in state]
    progress = onboarding.Onboarding(steps)
    assert progress.poll() is steps[0]
    state["a"] = True
    assert progress.poll() is steps[1]
    state["b"] = True
    assert progress.poll() is None


def test_open_settings_falls_back_to_legacy_url():
    step = onboarding.Step(
        "x", "x", "", "modern://", lambda: False, lambda: None, legacy_url="old://"
    )
    tried: list[str] = []

    def opener(url: str) -> bool:
        tried.append(url)
        return url == "old://"

    assert onboarding.open_settings(step, opener)
    assert tried == ["modern://", "old://"]


def test_open_settings_reports_failure():
    step = onboarding.Step("x", "x", "", "modern://", lambda: False, lambda: None)
    assert onboarding.open_settings(step, lambda url: False) is False


def test_real_steps_have_modern_and_legacy_urls():
    for step in onboarding.required_steps(Settings()):
        assert step.settings_url.startswith("x-apple.systempreferences:com.apple.settings.")
        assert step.legacy_url.startswith("x-apple.systempreferences:com.apple.preference.")


def test_grant_note_names_launcher_when_not_bundled(monkeypatch):
    monkeypatch.delattr("sys.frozen", raising=False)
    assert "Orca" in onboarding.grant_note()
    monkeypatch.setattr("sys.frozen", "macosx_app", raising=False)
    assert onboarding.grant_note() == "In the list, enable Cluelee."
