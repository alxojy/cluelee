"""`TriggerSource` backed by one session CGEventTap (thin PyObjC shell over `keymap`)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from cluelee.config import HotkeysConfig
from cluelee.core.types import TriggerAction, TriggerEvent
from cluelee.trigger.keymap import PASS, Decision, KeyMapper
from cluelee.trigger.permissions import ACCESSIBILITY_MESSAGE

NX_SYSDEFINED = 14
SYSTEM_DEFINED_SUBTYPE_MEDIA = 8

DetectHook = Callable[[str, TriggerAction], None]


class AccessibilityError(RuntimeError):
    """The event tap could not be created, almost always a missing Accessibility grant."""


class EventTapTrigger:
    """Fires `TriggerEvent`s from brightness keys and chords.

    The callback only classifies and posts; anything slow risks
    kCGEventTapDisabledByTimeout. `on_detect(key_name, action)` is an optional hook used by
    `cluelee trigger test` to show which key fired.
    """

    def __init__(
        self,
        hotkeys: HotkeysConfig,
        on_detect: DetectHook | None = None,
        *,
        quartz: Any = None,
        appkit: Any = None,
        mapper: KeyMapper | None = None,
    ) -> None:
        if quartz is None:
            import Quartz

            quartz = Quartz
        if appkit is None:
            import AppKit

            appkit = AppKit
        self._q = quartz
        self._ak = appkit
        self._mapper = mapper or KeyMapper(hotkeys)
        self._on_detect = on_detect
        self._on_trigger: Callable[[TriggerEvent], None] | None = None
        self._tap: Any = None
        self._source: Any = None

    def start(self, on_trigger: Callable[[TriggerEvent], None]) -> None:
        q = self._q
        self._on_trigger = on_trigger
        mask = (
            (1 << NX_SYSDEFINED)
            | (1 << q.kCGEventKeyDown)
            | (1 << q.kCGEventKeyUp)
            | (1 << q.kCGEventFlagsChanged)
        )
        tap = q.CGEventTapCreate(
            q.kCGSessionEventTap,
            q.kCGHeadInsertEventTap,
            q.kCGEventTapOptionDefault,
            mask,
            self._callback,
            None,
        )
        if tap is None:
            raise AccessibilityError(ACCESSIBILITY_MESSAGE)
        self._tap = tap
        self._source = q.CFMachPortCreateRunLoopSource(None, tap, 0)
        q.CFRunLoopAddSource(q.CFRunLoopGetMain(), self._source, q.kCFRunLoopCommonModes)
        q.CGEventTapEnable(tap, True)

    def stop(self) -> None:
        q = self._q
        if self._tap is not None:
            q.CGEventTapEnable(self._tap, False)
        if self._source is not None:
            q.CFRunLoopRemoveSource(q.CFRunLoopGetMain(), self._source, q.kCFRunLoopCommonModes)
        self._tap = None
        self._source = None
        self._on_trigger = None

    def _callback(self, proxy: Any, event_type: int, event: Any, refcon: Any) -> Any:
        q = self._q
        if event_type in (q.kCGEventTapDisabledByTimeout, q.kCGEventTapDisabledByUserInput):
            if self._tap is not None:
                q.CGEventTapEnable(self._tap, True)
            return event
        decision = self._classify(event_type, event)
        if decision.action is not None and decision.key_name is not None:
            if self._on_detect is not None:
                self._on_detect(decision.key_name, decision.action)
            if self._on_trigger is not None:
                self._on_trigger(TriggerEvent(decision.action))
        return None if decision.swallow else event

    def _classify(self, event_type: int, event: Any) -> Decision:
        q = self._q
        if event_type == NX_SYSDEFINED:
            ns_event = self._ak.NSEvent.eventWithCGEvent_(event)
            if ns_event is None or ns_event.subtype() != SYSTEM_DEFINED_SUBTYPE_MEDIA:
                return PASS
            return self._mapper.on_system_defined(int(ns_event.data1()))
        if event_type in (q.kCGEventKeyDown, q.kCGEventKeyUp):
            keycode = int(q.CGEventGetIntegerValueField(event, q.kCGKeyboardEventKeycode))
            flags = int(q.CGEventGetFlags(event))
            if event_type == q.kCGEventKeyUp:
                return self._mapper.on_key_up(keycode, flags)
            repeat = bool(q.CGEventGetIntegerValueField(event, q.kCGKeyboardEventAutorepeat))
            return self._mapper.on_key_down(keycode, flags, repeat)
        return PASS
