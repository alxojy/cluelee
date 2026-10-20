import pytest

from cluelee.core.fakes import FakeScreen
from cluelee.core.types import ScreenImage
from cluelee.screen.context import UNAVAILABLE_MESSAGE, Mode, ScreenContext, wants_image

SHOT = ScreenImage(image=b"jpeg", width=10, height=5, display_id=1)


async def fake_ocr(image: bytes) -> str:
    return "text"


def make(mode: Mode, allowed: bool = True, messages: list[str] | None = None) -> ScreenContext:
    return ScreenContext(
        FakeScreen(SHOT),
        mode,
        preflight=lambda: allowed,
        ocr=fake_ocr,
        on_unavailable=(messages if messages is not None else []).append,
    )


async def test_off_takes_no_capture_and_needs_no_permission() -> None:
    capturer = FakeScreen(SHOT)
    calls: list[int] = []
    ctx = ScreenContext(capturer, "off", preflight=lambda: calls.append(1) or False)
    assert await ctx.get(True) is None
    assert calls == []


async def test_image_mode() -> None:
    assert await make("image").get(False) == SHOT


async def test_ocr_mode_sends_text_only() -> None:
    result = await make("ocr").get(True)
    assert result is not None
    assert result.image == b"" and result.ocr_text == "text"


@pytest.mark.parametrize(("vision", "expect_image"), [(True, True), (False, False)])
async def test_auto_mode(vision: bool, expect_image: bool) -> None:
    result = await make("auto").get(vision)
    assert result is not None
    assert bool(result.image) is expect_image
    assert (result.ocr_text is None) is expect_image


@pytest.mark.parametrize(
    ("accepts", "provider", "prefer", "expected"),
    [
        (True, "anthropic", ["groq"], True),
        (True, "groq", ["groq"], False),
        (True, "GROQ", ["groq"], False),
        (True, "groq", [], True),
        (False, "anthropic", ["groq"], False),
    ],
)
def test_auto_prefers_text_for_listed_providers(
    accepts: bool, provider: str, prefer: list[str], expected: bool
) -> None:
    assert wants_image(accepts, provider, prefer) is expected


async def test_auto_with_groq_sends_ocr_text_not_image() -> None:
    result = await make("auto").get(wants_image(True, "groq", ["groq"]))
    assert result is not None and result.image == b"" and result.ocr_text == "text"


async def test_missing_permission_reports_once() -> None:
    messages: list[str] = []
    ctx = make("image", allowed=False, messages=messages)
    assert await ctx.get(True) is None
    assert await ctx.get(True) is None
    assert messages == [UNAVAILABLE_MESSAGE]


def test_doctor_check_with_preflight_false(monkeypatch: pytest.MonkeyPatch) -> None:
    from cluelee.screen import doctor

    monkeypatch.setattr(doctor, "has_permission", lambda: False)
    ok, detail = doctor.CHECKS[0].run()
    assert not ok and "Screen Recording" in detail
