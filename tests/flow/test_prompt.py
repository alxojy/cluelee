"""Snapshot tests of the composed prompt. Regenerate with UPDATE_SNAPSHOTS=1."""

import os
from pathlib import Path

import pytest

from cluelee.config import AnswerConfig
from cluelee.core.types import ScreenImage, TranscriptSegment
from cluelee.flow.prompt import BUILTIN_PROFILES, compose, load_profile

SNAPSHOTS = Path(__file__).parent / "snapshots"

SEGMENTS = [
    TranscriptSegment("Thanks for joining.", "system", 100.0, 102.0),
    TranscriptSegment("Happy to be here.", "mic", 103.0, 104.0),
    TranscriptSegment("How would you reverse a linked list?", "system", 165.0, 168.0),
]
IMAGE = ScreenImage(image=b"\xff\xd8jpeg", width=10, height=10, display_id=1)
OCR = ScreenImage(image=b"", width=10, height=10, display_id=1, ocr_text="def reverse(head): ...")


def check(name: str, text: str) -> None:
    path = SNAPSHOTS / f"{name}.txt"
    if os.environ.get("UPDATE_SNAPSHOTS") == "1":
        path.write_text(text)
    assert text == path.read_text(), f"{name} differs from its snapshot"


@pytest.mark.parametrize("profile", BUILTIN_PROFILES)
def test_system_prompt_per_profile(profile: str) -> None:
    cfg = AnswerConfig(profile=profile)
    check(f"system_{profile}", compose(cfg, SEGMENTS, None, ()).system)


def test_user_prompt_with_image() -> None:
    prompt = compose(AnswerConfig(), SEGMENTS, IMAGE, ())
    assert prompt.image is IMAGE
    check("user_image", prompt.user)


def test_user_prompt_with_ocr_text() -> None:
    prompt = compose(AnswerConfig(), SEGMENTS, OCR, ("Iterate and flip each next pointer.",))
    assert prompt.image is None
    check("user_ocr_history", prompt.user)


def test_user_prompt_empty_transcript_no_screen() -> None:
    check("user_empty", compose(AnswerConfig(), [], None, ()).user)


def test_context_file_and_instructions(tmp_path: Path) -> None:
    resume = tmp_path / "resume.md"
    resume.write_text("Jane Doe, 8 years of Go.\n")
    cfg = AnswerConfig(profile="interview", context_file=resume, instructions="Answer in French.")
    check("system_interview_resume", compose(cfg, SEGMENTS, None, ()).system)


def test_custom_profile_path(tmp_path: Path) -> None:
    custom = tmp_path / "mine.md"
    custom.write_text("You are a pirate.\n")
    assert load_profile(str(custom)) == "You are a pirate."


def test_unknown_profile_is_an_error() -> None:
    with pytest.raises(FileNotFoundError, match="answer.profile"):
        load_profile("nope")


def test_missing_context_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="context_file"):
        compose(AnswerConfig(context_file=tmp_path / "x.md"), [], None, ())
