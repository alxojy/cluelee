import os

import pytest

from cluelee.screen.capture import DisplayInfo, SCKScreenCapturer, pick_display, scaled_size

MAIN = DisplayInfo(1, 0, 0, 1512, 982)
EXTERNAL = DisplayInfo(2, 1512, -200, 2560, 1440)


def test_scaled_size_retina_5k() -> None:
    assert scaled_size(5120, 2880, 1568) == (1568, 882)


def test_scaled_size_portrait_and_small() -> None:
    assert scaled_size(1000, 2000, 1000) == (500, 1000)
    assert scaled_size(800, 600, 1568) == (800, 600)


def test_pick_display_by_pointer() -> None:
    assert pick_display([MAIN, EXTERNAL], 100, 100) == MAIN
    assert pick_display([MAIN, EXTERNAL], 2000, 500) == EXTERNAL


def test_pick_display_fallback_and_empty() -> None:
    assert pick_display([MAIN, EXTERNAL], -5000, -5000) == MAIN
    assert pick_display([], 0, 0) is None


@pytest.mark.live
async def test_live_capture_size_and_latency() -> None:
    import time

    cap = SCKScreenCapturer(1568)
    await cap.capture()  # warm the shareable-content cache
    t0 = time.perf_counter()
    shot = await cap.capture()
    elapsed = time.perf_counter() - t0
    assert shot is not None
    assert max(shot.width, shot.height) <= 1568
    assert shot.image[:2] == b"\xff\xd8"
    assert elapsed < 0.3, elapsed
    assert os.environ["CLUELEE_LIVE"] == "1"
