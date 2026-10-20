"""Pure event classification: no PyObjC, so repeat/debounce/swallow logic is unit tested."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast, get_args

from cluelee.config import HotkeysConfig
from cluelee.core.types import TriggerAction
from cluelee.trigger.chords import MODIFIER_MASK, Chord, parse_chord

NX_KEYTYPE_BRIGHTNESS_UP = 2
NX_KEYTYPE_BRIGHTNESS_DOWN = 3
KEY_STATE_DOWN = 0xA
KEY_STATE_UP = 0xB
# F1/F2 as standard function keys (built-in keyboard).
KVK_F1 = 122
KVK_F2 = 120

_FKEYS = {KVK_F2: "brightness_up", KVK_F1: "brightness_down"}
_ACTIONS = frozenset(get_args(TriggerAction))
CHORD_ACTIONS: tuple[TriggerAction, ...] = (
    "answer",
    "toggle_overlay",
    "toggle_transcript",
    "clear",
    "scroll_up",
    "scroll_down",
    "quit",
)


@dataclass(frozen=True)
class Decision:
    """What to do with one event: let it through or swallow it, and optionally fire."""

    swallow: bool = False
    key_name: str | None = None
    action: TriggerAction | None = None


PASS = Decision()


def decode_system_defined(data1: int) -> tuple[int, bool, bool]:
    """Return (key_type, is_down, is_repeat) for a subtype-8 system-defined event, or
    key_type -1 when the key state is neither down nor up."""
    key_type = (data1 >> 16) & 0xFFFF
    state = (data1 >> 8) & 0xFF
    if state not in (KEY_STATE_DOWN, KEY_STATE_UP):
        return -1, False, False
    return key_type, state == KEY_STATE_DOWN, bool(data1 & 1)


class KeyMapper:
    def __init__(
        self,
        hotkeys: HotkeysConfig,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._swallow = hotkeys.swallow
        self._debounce = hotkeys.debounce_ms / 1000.0
        self._clock = clock
        self._brightness: dict[str, TriggerAction | None] = {
            "brightness_up": _action(hotkeys.brightness_up),
            "brightness_down": _action(hotkeys.brightness_down),
        }
        self._chords: list[tuple[Chord, TriggerAction]] = []
        for action in CHORD_ACTIONS:
            chord = parse_chord(getattr(hotkeys.chords, action), action)
            if chord is not None:
                self._chords.append((chord, action))
        self._last_press: dict[str, float] = {}
        self._swallowed_keycodes: set[int] = set()

    def on_system_defined(self, data1: int) -> Decision:
        key_type, is_down, is_repeat = decode_system_defined(data1)
        name = {
            NX_KEYTYPE_BRIGHTNESS_UP: "brightness_up",
            NX_KEYTYPE_BRIGHTNESS_DOWN: "brightness_down",
        }.get(key_type)
        if name is None:
            return PASS  # volume and other media keys are untouched
        return self._brightness_decision(name, is_down, is_repeat)

    def on_key_down(self, keycode: int, flags: int, repeat: bool) -> Decision:
        flags &= MODIFIER_MASK
        for chord, action in self._chords:
            if chord.matches(keycode, flags):
                self._swallowed_keycodes.add(keycode)
                if repeat:
                    return Decision(swallow=True)
                return self._press(f"chord:{action}", action, swallow=True)
        name = _FKEYS.get(keycode)
        if name is not None and flags == 0:
            return self._brightness_decision(name, True, repeat)
        return PASS

    def on_key_up(self, keycode: int, flags: int) -> Decision:
        if keycode in self._swallowed_keycodes:
            self._swallowed_keycodes.discard(keycode)
            return Decision(swallow=True)
        name = _FKEYS.get(keycode)
        if name is not None and self._brightness[name] is not None:
            return Decision(swallow=self._swallow)
        return PASS

    def _brightness_decision(self, name: str, is_down: bool, is_repeat: bool) -> Decision:
        action = self._brightness[name]
        if action is None:
            return PASS
        if not is_down or is_repeat:
            return Decision(swallow=self._swallow)
        return self._press(name, action, swallow=self._swallow)

    def _press(self, name: str, action: TriggerAction, swallow: bool) -> Decision:
        now = self._clock()
        last = self._last_press.get(name)
        if last is not None and now - last < self._debounce:
            return Decision(swallow=swallow)
        self._last_press[name] = now
        return Decision(swallow=swallow, key_name=name, action=action)


def _action(name: str) -> TriggerAction | None:
    if name in _ACTIONS:
        return cast(TriggerAction, name)
    return None  # "none"
