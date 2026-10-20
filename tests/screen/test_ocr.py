from pathlib import Path

from cluelee.screen.ocr import TextBox, group_lines, recognize_text

FIXTURE = Path(__file__).parent.parent / "fixtures" / "code_screenshot.png"


def test_group_lines_reading_order() -> None:
    boxes = [
        TextBox("world", 0.5, 0.80, 0.2, 0.05),
        TextBox("second", 0.1, 0.50, 0.2, 0.05),
        TextBox("hello", 0.1, 0.81, 0.2, 0.05),
    ]
    assert group_lines(boxes) == "hello world\nsecond"


def test_ocr_code_screenshot_lines_in_order() -> None:
    text = recognize_text(FIXTURE.read_bytes())
    lines = [ln.strip() for ln in text.splitlines()]
    needles = ["def total_price", "subtotal = sum", "return round"]
    positions = [next(i for i, ln in enumerate(lines) if n in ln) for n in needles]
    assert positions == sorted(positions)
