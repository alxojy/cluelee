from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from cluelee.core.ports import Overlay
from cluelee.overlay.panel import OverlayOptions, OverlayWindow, SavedPosition, Screen
from cluelee.overlay.render import (
    WebOverlay,
    eval_js_sync,
    js_call,
    load_page,
    make_web_view,
    spin_runloop,
)

MAIN = Screen(1, (0, 0, 1440, 875))


class NullStore:
    def load(self) -> SavedPosition | None:
        return None

    def save(self, position: SavedPosition) -> None:
        pass

    def clear(self) -> None:
        pass


@pytest.fixture
def overlay() -> Iterator[WebOverlay]:
    window = OverlayWindow(OverlayOptions(), lambda f: f(), NullStore(), lambda: [MAIN])
    o = WebOverlay(OverlayOptions(), lambda f: f(), model="test-model", window=window)
    yield o
    window.panel.close()


def rendered(o: WebOverlay) -> str:
    spin_runloop(0.15)
    return str(eval_js_sync(o.view, "renderedHTML()"))


def text_of(o: WebOverlay, selector: str) -> str:
    return str(eval_js_sync(o.view, f"document.querySelector({selector!r}).textContent"))


def test_implements_overlay_port(overlay: WebOverlay) -> None:
    assert isinstance(overlay, Overlay)


def test_fenced_code_block_is_rendered_and_highlighted() -> None:
    window = OverlayWindow(OverlayOptions(), lambda f: f(), NullStore(), lambda: [MAIN])
    view = make_web_view(window.effect_view.bounds())
    window.add_content_view(view)
    try:
        load_page(view)
        eval_js_sync(view, "beginAnswer()")
        eval_js_sync(view, js_call("appendChunk", "# Title\n\n- one\n- **two**\n\n```python\n"))
        eval_js_sync(view, js_call("appendChunk", "def f():\n    return 1\n```\n"))
        eval_js_sync(view, "endAnswer()")
        html = str(eval_js_sync(view, "renderedHTML()"))
    finally:
        window.panel.close()
    assert "<h1>Title</h1>" in html
    assert "<strong>two</strong>" in html
    assert '<pre><code class="hljs language-python">' in html
    assert 'class="hljs-keyword"' in html


def test_status_line_shows_state_and_model(overlay: WebOverlay) -> None:
    overlay.set_status("Thinking…")
    spin_runloop(0.05)
    assert text_of(overlay, "#status-text") == "Thinking…"
    assert text_of(overlay, "#status-model") == "test-model"


def test_error_status_keeps_visible_error_class(overlay: WebOverlay) -> None:
    overlay.set_error("auth failed")
    spin_runloop(0.05)
    assert eval_js_sync(overlay.view, "document.getElementById('status-text').className") == "error"


def test_hostile_text_renders_literally(overlay: WebOverlay) -> None:
    hostile = (
        "a </script><script>window.pwned=1</script> `tick` \"q\" 's' \\ \u2028 "
        '<img src=x onerror="window.pwned=1">'
    )
    overlay.begin_answer()
    overlay.append(hostile)
    overlay.end_answer()
    html = rendered(overlay)
    assert eval_js_sync(overlay.view, "window.pwned === undefined") in (True, 1)
    assert "&lt;/script&gt;" in html
    assert "<img" not in html
    assert "<code>tick</code>" in html
    assert '"q"' in html


def test_inline_backticks_are_data_not_code_of_the_page(overlay: WebOverlay) -> None:
    overlay.begin_answer()
    overlay.append("```\n</script>\n```")
    overlay.end_answer()
    assert "&lt;/script&gt;" in rendered(overlay)


def test_begin_answer_clears_previous(overlay: WebOverlay) -> None:
    overlay.begin_answer()
    overlay.append("first")
    overlay.end_answer()
    overlay.begin_answer()
    overlay.append("second")
    overlay.end_answer()
    html = rendered(overlay)
    assert "second" in html and "first" not in html


def test_follows_new_text_unless_scrolled_up(overlay: WebOverlay) -> None:
    def scroll_state() -> tuple[float, float, float]:
        top = eval_js_sync(overlay.view, "content.scrollTop")
        height = eval_js_sync(overlay.view, "content.scrollHeight")
        client = eval_js_sync(overlay.view, "content.clientHeight")
        return top, height, client

    lines = "\n\n".join(f"line {i}" for i in range(120))
    overlay.begin_answer()
    overlay.append(lines)
    overlay.end_answer()
    top, height, client = scroll_state()
    assert top + client >= height - 2  # followed to the bottom

    eval_js_sync(overlay.view, "content.scrollTop = 0")
    overlay.append("\n\nmore")
    overlay.end_answer()
    top, _, _ = scroll_state()
    assert top == 0  # user scrolled up: not yanked back down


def test_scroll_action_moves_content(overlay: WebOverlay) -> None:
    overlay.begin_answer()
    overlay.append("\n\n".join(f"line {i}" for i in range(120)))
    overlay.end_answer()
    eval_js_sync(overlay.view, "content.scrollTop = 0")
    overlay.scroll("down")
    spin_runloop(0.05)
    assert float(eval_js_sync(overlay.view, "content.scrollTop")) > 0


def test_js_call_escapes_into_inert_literals() -> None:
    script = js_call("appendChunk", "</script>`'\" ")
    assert "</script>" not in script
    assert " " not in script
    assert script.startswith("appendChunk(") and script.endswith(")")


def test_hide_keeps_answer(overlay: WebOverlay) -> None:
    overlay.begin_answer()
    overlay.append("keep me")
    overlay.end_answer()
    overlay.show()
    overlay.toggle()
    overlay.toggle()
    assert "keep me" in rendered(overlay)


def test_listening_shows_last_three_transcript_lines(overlay: WebOverlay) -> None:
    for i in range(5):
        overlay.add_transcript("them" if i % 2 == 0 else "me", f"line {i}")
    html = rendered(overlay)
    assert "line 0" not in html and "line 1" not in html
    assert all(f"line {i}" in html for i in (2, 3, 4))
    assert html.index("line 2") < html.index("line 4")


def test_answer_replaces_listening_lines_and_toggle_shows_full_transcript(
    overlay: WebOverlay,
) -> None:
    for i in range(5):
        overlay.add_transcript("them", f"line {i}")
    overlay.begin_answer()
    overlay.append("the answer")
    overlay.end_answer()
    html = rendered(overlay)
    assert "the answer" in html and "line 4" not in html

    overlay.toggle_transcript()
    html = rendered(overlay)
    assert all(f"line {i}" in html for i in range(5)) and "the answer" not in html

    overlay.toggle_transcript()
    assert "the answer" in rendered(overlay)


def test_transcript_text_is_html_escaped(overlay: WebOverlay) -> None:
    overlay.add_transcript("them", '<img src=x onerror="window.pwned=1"> </script> & "q"')
    overlay.toggle_transcript()
    html = rendered(overlay)
    assert eval_js_sync(overlay.view, "window.pwned === undefined") in (True, 1)
    assert "<img" not in html
    assert "&lt;img" in html and "&lt;/script&gt;" in html and "&amp;" in html


def test_transcript_view_follows_unless_scrolled_up(overlay: WebOverlay) -> None:
    def scroll_state() -> tuple[float, float, float]:
        return (
            eval_js_sync(overlay.view, "content.scrollTop"),
            eval_js_sync(overlay.view, "content.scrollHeight"),
            eval_js_sync(overlay.view, "content.clientHeight"),
        )

    overlay.toggle_transcript()
    for i in range(120):
        overlay.add_transcript("them", f"line {i}")
    rendered(overlay)
    top, height, client = scroll_state()
    assert top + client >= height - 2

    eval_js_sync(overlay.view, "content.scrollTop = 0")
    overlay.add_transcript("me", "newest")
    rendered(overlay)
    assert scroll_state()[0] == 0


def test_clear_transcript_empties_listening_view(overlay: WebOverlay) -> None:
    overlay.add_transcript("them", "gone soon")
    assert "gone soon" in rendered(overlay)
    overlay.clear_transcript()
    assert "gone soon" not in rendered(overlay)


_: Any = None
