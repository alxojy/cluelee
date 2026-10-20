import pytest

from cluelee.config import ConfigError
from cluelee.trigger.chords import ALT, CMD, CTRL, SHIFT, parse_chord


@pytest.mark.parametrize(
    ("text", "modifiers", "keycode"),
    [
        ("cmd+enter", CMD, 36),
        ("cmd+backslash", CMD, 42),
        ("cmd+shift+k", CMD | SHIFT, 40),
        ("cmd+up", CMD, 126),
        ("cmd+down", CMD, 125),
        ("cmd+shift+q", CMD | SHIFT, 12),
        ("Ctrl+Alt+1", CTRL | ALT, 18),
    ],
)
def test_parse(text: str, modifiers: int, keycode: int) -> None:
    chord = parse_chord(text, "answer")
    assert chord is not None
    assert (chord.modifiers, chord.keycode) == (modifiers, keycode)
    assert chord.matches(keycode, modifiers)
    assert not chord.matches(keycode, 0)


def test_empty_disables() -> None:
    assert parse_chord("", "answer") is None


@pytest.mark.parametrize("text", ["cmd+bogus", "hyper+k", "k", "cmd+", "cmd+shift"])
def test_invalid_names_the_chord(text: str) -> None:
    with pytest.raises(ConfigError) as err:
        parse_chord(text, "clear")
    assert repr(text) in str(err.value) and "hotkeys.chords.clear" in str(err.value)
