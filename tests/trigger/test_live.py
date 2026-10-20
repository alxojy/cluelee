"""Live check (CLUELEE_LIVE=1, needs Accessibility): post synthetic keys through the real tap."""

import pytest

from cluelee.config import HotkeysConfig
from cluelee.core.types import TriggerEvent
from cluelee.trigger.event_tap import EventTapTrigger
from cluelee.trigger.permissions import accessibility_trusted

pytestmark = pytest.mark.live


def _pump(seconds: float) -> None:
    import Quartz

    Quartz.CFRunLoopRunInMode(Quartz.kCFRunLoopDefaultMode, seconds, False)


def _post_brightness(key_type: int) -> None:
    import AppKit
    import Quartz

    for state in (0xA, 0xB):
        ev = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(  # noqa: E501
            14, (0, 0), 0, 0, 0, None, 8, (key_type << 16) | (state << 8), -1
        )
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev.CGEvent())


def test_synthetic_keys_fire_and_are_swallowed() -> None:
    import Quartz

    if not accessibility_trusted():
        pytest.skip("Accessibility not granted to this terminal")

    leaked: list[int] = []

    def passive(proxy: object, etype: int, event: object, refcon: object) -> object:
        leaked.append(etype)
        return event

    # Listen-only tap placed after ours: it only sees events we did not swallow.
    mask = (1 << 14) | (1 << Quartz.kCGEventKeyDown)
    tail = Quartz.CGEventTapCreate(
        Quartz.kCGSessionEventTap,
        Quartz.kCGTailAppendEventTap,
        Quartz.kCGEventTapOptionListenOnly,
        mask,
        passive,
        None,
    )
    assert tail is not None
    src = Quartz.CFMachPortCreateRunLoopSource(None, tail, 0)
    Quartz.CFRunLoopAddSource(Quartz.CFRunLoopGetMain(), src, Quartz.kCFRunLoopCommonModes)
    Quartz.CGEventTapEnable(tail, True)

    got: list[TriggerEvent] = []
    trigger = EventTapTrigger(HotkeysConfig())
    trigger.start(got.append)
    try:
        _post_brightness(2)
        _pump(0.5)
        f2 = Quartz.CGEventCreateKeyboardEvent(None, 120, True)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, f2)
        _pump(0.5)
    finally:
        trigger.stop()
        Quartz.CFRunLoopRemoveSource(Quartz.CFRunLoopGetMain(), src, Quartz.kCFRunLoopCommonModes)
    # debounce (250 ms default) is shorter than the 0.5 s pump between the two presses
    assert [e.action for e in got] == ["answer", "answer"]
    assert leaked == []
