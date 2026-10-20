"""Parse and match fallback chords such as ``cmd+shift+k`` (US-layout keycodes)."""

from __future__ import annotations

from dataclasses import dataclass

from cluelee.config import ConfigError

# Device-independent CGEventFlags bits.
SHIFT = 0x00020000
CTRL = 0x00040000
ALT = 0x00080000
CMD = 0x00100000
MODIFIER_MASK = SHIFT | CTRL | ALT | CMD

_MODIFIERS = {
    "cmd": CMD,
    "command": CMD,
    "shift": SHIFT,
    "ctrl": CTRL,
    "control": CTRL,
    "alt": ALT,
    "opt": ALT,
    "option": ALT,
}

_KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9,
    "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17,
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "=": 24, "9": 25, "7": 26,
    "-": 27, "8": 28, "0": 29, "]": 30, "o": 31, "u": 32, "[": 33, "i": 34, "p": 35,
    "l": 37, "j": 38, "'": 39, "k": 40, ";": 41, "\\": 42, ",": 43, "/": 44, "n": 45,
    "m": 46, ".": 47, "`": 50,
    "enter": 36, "return": 36, "tab": 48, "space": 49, "backspace": 51, "delete": 51,
    "escape": 53, "esc": 53, "left": 123, "right": 124, "down": 125, "up": 126,
    "backslash": 42, "slash": 44, "comma": 43, "period": 47, "semicolon": 41,
    "quote": 39, "minus": 27, "equals": 24,
}  # fmt: skip


@dataclass(frozen=True)
class Chord:
    modifiers: int
    keycode: int

    def matches(self, keycode: int, flags: int) -> bool:
        return keycode == self.keycode and (flags & MODIFIER_MASK) == self.modifiers


def parse_chord(text: str, name: str = "chord") -> Chord | None:
    """Parse ``text``; ``""`` disables the chord (None). Raises ConfigError naming ``name``."""
    if text.strip() == "":
        return None

    def bad(reason: str) -> ConfigError:
        return ConfigError(f"invalid config: hotkeys.chords.{name} = {text!r}: {reason}")

    parts = [p.strip().lower() for p in text.split("+")]
    *mods, key = parts
    modifiers = 0
    for mod in mods:
        if mod not in _MODIFIERS:
            raise bad(f"unknown modifier {mod!r}; use cmd, shift, ctrl or alt")
        modifiers |= _MODIFIERS[mod]
    if key in _MODIFIERS or key not in _KEYCODES:
        raise bad(f"unknown key {key!r}")
    if not modifiers:
        raise bad("a chord needs at least one modifier (cmd, shift, ctrl, alt)")
    return Chord(modifiers, _KEYCODES[key])
