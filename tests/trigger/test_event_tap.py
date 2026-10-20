from types import SimpleNamespace
from typing import Any

import pytest
from typer.testing import CliRunner

from cluelee import cli as root_cli
from cluelee.config import HotkeysConfig
from cluelee.core.fakes import FakeTrigger
from cluelee.core.types import TriggerEvent
from cluelee.trigger import cli as trigger_cli
from cluelee.trigger import doctor, permissions
from cluelee.trigger.chords import CMD
from cluelee.trigger.event_tap import NX_SYSDEFINED, AccessibilityError, EventTapTrigger

Q = SimpleNamespace(
    kCGEventKeyDown=10,
    kCGEventKeyUp=11,
    kCGEventFlagsChanged=12,
    kCGEventTapDisabledByTimeout=-2,
    kCGEventTapDisabledByUserInput=-1,
    kCGKeyboardEventKeycode=9,
    kCGKeyboardEventAutorepeat=8,
    kCGSessionEventTap=1,
    kCGHeadInsertEventTap=0,
    kCGEventTapOptionDefault=0,
    kCFRunLoopCommonModes="common",
)


class FakeEvent:
    def __init__(self, keycode: int = 0, flags: int = 0, repeat: int = 0, data1: int = 0):
        self.keycode, self.flags, self.repeat, self.data1 = keycode, flags, repeat, data1


class FakeQuartz:
    def __init__(self, tap: object | None = "tap") -> None:
        self.__dict__.update(vars(Q))
        self.tap = tap
        self.enabled: list[bool] = []
        self.callback: Any = None
        self.sources: list[str] = []

    def CGEventTapCreate(self, *args: Any) -> object | None:
        self.callback = args[4]
        return self.tap

    def CFMachPortCreateRunLoopSource(self, *_: Any) -> str:
        return "source"

    def CFRunLoopGetMain(self) -> str:
        return "main"

    def CFRunLoopAddSource(self, loop: str, src: str, mode: str) -> None:
        self.sources.append(src)

    def CFRunLoopRemoveSource(self, loop: str, src: str, mode: str) -> None:
        self.sources.remove(src)

    def CGEventTapEnable(self, tap: object, on: bool) -> None:
        self.enabled.append(on)

    def CGEventGetIntegerValueField(self, event: FakeEvent, field: int) -> int:
        return event.keycode if field == Q.kCGKeyboardEventKeycode else event.repeat

    def CGEventGetFlags(self, event: FakeEvent) -> int:
        return event.flags


class FakeAppKit:
    class NSEvent:
        @staticmethod
        def eventWithCGEvent_(event: FakeEvent) -> Any:
            return SimpleNamespace(subtype=lambda: 8, data1=lambda: event.data1)


def make() -> tuple[EventTapTrigger, FakeQuartz, list[TriggerEvent], list[tuple[str, str]]]:
    q = FakeQuartz()
    detected: list[tuple[str, str]] = []
    tap = EventTapTrigger(
        HotkeysConfig(), lambda k, a: detected.append((k, a)), quartz=q, appkit=FakeAppKit
    )
    got: list[TriggerEvent] = []
    tap.start(got.append)
    return tap, q, got, detected


def test_brightness_press_fires_and_is_swallowed() -> None:
    _, q, got, detected = make()
    out = q.callback(None, NX_SYSDEFINED, FakeEvent(data1=(2 << 16) | (0xA << 8)), None)
    assert out is None
    assert got == [TriggerEvent("answer")] and detected == [("brightness_up", "answer")]
    assert q.enabled == [True]


def test_unrelated_events_pass_through() -> None:
    _, q, got, _ = make()
    volume = FakeEvent(data1=(0 << 16) | (0xA << 8))
    typed = FakeEvent(keycode=0, flags=0)
    assert q.callback(None, NX_SYSDEFINED, volume, None) is volume
    assert q.callback(None, Q.kCGEventKeyDown, typed, None) is typed
    assert got == []


def test_chord_swallowed() -> None:
    _, q, got, _ = make()
    assert q.callback(None, Q.kCGEventKeyDown, FakeEvent(keycode=36, flags=CMD), None) is None
    assert got == [TriggerEvent("answer")]


@pytest.mark.parametrize("kind", [-2, -1])
def test_tap_reenabled_after_disable(kind: int) -> None:
    _, q, got, _ = make()
    event = FakeEvent()
    assert q.callback(None, kind, event, None) is event
    assert q.enabled == [True, True]
    q.callback(None, NX_SYSDEFINED, FakeEvent(data1=(3 << 16) | (0xA << 8)), None)
    assert got == [TriggerEvent("toggle_overlay")]


def test_stop_disables_and_removes_source() -> None:
    tap, q, _, _ = make()
    tap.stop()
    assert q.enabled == [True, False] and q.sources == []


def test_start_without_permission_raises() -> None:
    tap = EventTapTrigger(HotkeysConfig(), quartz=FakeQuartz(tap=None), appkit=FakeAppKit)
    with pytest.raises(AccessibilityError, match="System Settings"):
        tap.start(lambda e: None)


def test_doctor_check(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(permissions, "accessibility_trusted", lambda: True)
    assert doctor.check_accessibility() == (True, "granted")
    monkeypatch.setattr(permissions, "accessibility_trusted", lambda: False)
    ok, detail = doctor.check_accessibility()
    assert not ok and "System Settings > Privacy & Security > Accessibility" in detail
    assert doctor.CHECKS[0].name == "accessibility"


def test_cli_trigger_test_prints_detected_actions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    fake = FakeTrigger()
    hook: list[Any] = []

    def make_source(hotkeys: HotkeysConfig, on_detect: Any) -> FakeTrigger:
        hook.append(on_detect)
        return fake

    def wait() -> None:
        assert fake.running
        hook[0]("brightness_down", "toggle_overlay")
        raise KeyboardInterrupt

    monkeypatch.setattr(trigger_cli, "_make_source", make_source)
    monkeypatch.setattr(trigger_cli, "_wait", wait)
    result = CliRunner().invoke(
        root_cli.app, ["--config", str(tmp_path / "none.toml"), "trigger", "test"]
    )
    assert result.exit_code == 0, result.output
    assert "toggle_overlay  (brightness_down)" in result.output
    assert not fake.running


def test_cli_trigger_test_reports_missing_permission(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    class Denied(FakeTrigger):
        def start(self, on_trigger: Any) -> None:
            raise AccessibilityError(permissions.ACCESSIBILITY_MESSAGE)

    monkeypatch.setattr(trigger_cli, "_make_source", lambda h, d: Denied())
    result = CliRunner().invoke(
        root_cli.app, ["--config", str(tmp_path / "none.toml"), "trigger", "test"]
    )
    assert result.exit_code == 1 and "Accessibility" in result.output
