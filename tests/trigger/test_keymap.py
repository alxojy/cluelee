import pytest

from cluelee.config import HotkeysConfig
from cluelee.trigger.chords import CMD, SHIFT
from cluelee.trigger.keymap import KeyMapper


def data1(key_type: int, state: int, repeat: bool = False) -> int:
    return (key_type << 16) | (state << 8) | int(repeat)


UP, DOWN, VOLUME_UP = 2, 3, 0
KEY_DOWN, KEY_UP = 0xA, 0xB


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def mapper(clock: Clock | None = None, **kwargs: object) -> KeyMapper:
    return KeyMapper(HotkeysConfig(**kwargs), clock or Clock())  # type: ignore[arg-type]


def test_brightness_down_press_fires_and_swallows() -> None:
    d = mapper().on_system_defined(data1(UP, KEY_DOWN))
    assert (d.key_name, d.action, d.swallow) == ("brightness_up", "answer", True)
    d = mapper().on_system_defined(data1(DOWN, KEY_DOWN))
    assert (d.key_name, d.action) == ("brightness_down", "toggle_overlay")


def test_key_up_and_repeat_do_not_fire_but_are_swallowed() -> None:
    m = mapper()
    assert m.on_system_defined(data1(UP, KEY_DOWN)).action == "answer"
    for event in (data1(UP, KEY_DOWN, repeat=True), data1(UP, KEY_UP)):
        d = m.on_system_defined(event)
        assert d.action is None and d.swallow


def test_volume_key_passes_through() -> None:
    d = mapper().on_system_defined(data1(VOLUME_UP, KEY_DOWN))
    assert d.action is None and not d.swallow


def test_swallow_false_lets_event_through_but_fires() -> None:
    d = mapper(swallow=False).on_system_defined(data1(UP, KEY_DOWN))
    assert d.action == "answer" and not d.swallow


def test_none_action_passes_through() -> None:
    d = mapper(brightness_up="none").on_system_defined(data1(UP, KEY_DOWN))
    assert d.action is None and not d.swallow


def test_function_keys() -> None:
    m = mapper()
    assert m.on_key_down(120, 0, False).action == "answer"  # F2
    assert m.on_key_down(122, 0, False).action == "toggle_overlay"  # F1
    assert m.on_key_down(120, CMD, False).action is None  # modified F2 untouched


def test_held_key_for_two_seconds_fires_once() -> None:
    clock = Clock()
    m = mapper(clock)
    fired = []
    d = m.on_system_defined(data1(UP, KEY_DOWN))
    fired.append(d.action)
    for _ in range(40):  # auto-repeat at ~20 Hz over 2 s
        clock.now += 0.05
        fired.append(m.on_system_defined(data1(UP, KEY_DOWN, repeat=True)).action)
    fired.append(m.on_system_defined(data1(UP, KEY_UP)).action)
    assert [a for a in fired if a] == ["answer"]


def test_debounce_window() -> None:
    clock = Clock()
    m = mapper(clock)
    assert m.on_system_defined(data1(UP, KEY_DOWN)).action == "answer"
    clock.now += 0.1
    d = m.on_system_defined(data1(UP, KEY_DOWN))
    assert d.action is None and d.swallow
    clock.now += 0.2
    assert m.on_system_defined(data1(UP, KEY_DOWN)).action == "answer"
    # a different key is not debounced against this one
    assert m.on_system_defined(data1(DOWN, KEY_DOWN)).action == "toggle_overlay"


@pytest.mark.parametrize(
    ("keycode", "flags", "action"),
    [
        (36, CMD, "answer"),
        (42, CMD, "toggle_overlay"),
        (17, CMD | SHIFT, "toggle_transcript"),
        (40, CMD | SHIFT, "clear"),
        (126, CMD, "scroll_up"),
        (125, CMD, "scroll_down"),
        (12, CMD | SHIFT, "quit"),
    ],
)
def test_default_chords_fire_and_swallow(keycode: int, flags: int, action: str) -> None:
    m = mapper()
    d = m.on_key_down(keycode, flags, False)
    assert d.action == action and d.swallow
    assert m.on_key_up(keycode, flags).swallow  # matching key-up is swallowed too
    assert not m.on_key_up(keycode, flags).swallow  # then back to pass-through


def test_chord_ignores_extra_modifiers_and_plain_keys() -> None:
    m = mapper()
    assert m.on_key_down(36, 0, False).action is None
    assert m.on_key_down(36, CMD | SHIFT, False).action is None
    assert m.on_key_down(36, CMD | 0x800000, False).action == "answer"  # fn flag ignored


def test_disabled_chord() -> None:
    from cluelee.config import ChordsConfig

    m = KeyMapper(HotkeysConfig(chords=ChordsConfig(answer="")), Clock())
    d = m.on_key_down(36, CMD, False)
    assert d.action is None and not d.swallow
