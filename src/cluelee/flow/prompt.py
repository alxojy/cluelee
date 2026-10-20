"""Prompt composition: profile + user context + fixed rules (system); transcript, screen and
previous answers (user)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from cluelee.config import AnswerConfig
from cluelee.core.types import Prompt, ScreenImage, TranscriptSegment
from cluelee.transcribe.buffer import label

PROFILES_DIR = Path(__file__).parent / "profiles"
BUILTIN_PROFILES = ("general", "interview", "sales", "meeting")

RULES = """\
Rules:
- Be concise and lead with the answer. No preamble, no restating the question.
- Put code in fenced blocks with a language tag.
- In the transcript, `them` is everyone else on the call (system audio) and `me` is the user \
(microphone). Speech-to-text can contain errors; infer the intended words.
- Find the most recent question or request addressed to the user (`me`) and answer it directly.
- If the transcript has no question or request, summarise the last exchange in one or two \
sentences and suggest what the user could say next.
- Use the screen content when it is relevant, and ignore it when it is not."""

TASK = "Answer the most recent question or request now."
EMPTY_TRANSCRIPT = "(no speech captured yet)"
IMAGE_NOTE = "A screenshot of the user's screen is attached."
OCR_NOTE = "Text read from the user's screen (approximate OCR, layout may be lost):"


def load_profile(profile: str) -> str:
    if profile in BUILTIN_PROFILES:
        return (PROFILES_DIR / f"{profile}.md").read_text().strip()
    path = Path(profile).expanduser()
    if not path.is_file():
        raise FileNotFoundError(
            f"answer.profile {profile!r} is neither a built-in profile "
            f"({', '.join(BUILTIN_PROFILES)}) nor a readable Markdown file"
        )
    return path.read_text().strip()


def build_system(cfg: AnswerConfig) -> str:
    parts = [load_profile(cfg.profile)]
    if cfg.context_file is not None:
        path = cfg.context_file.expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"answer.context_file {str(cfg.context_file)!r} is not a file")
        parts.append(f"About the user:\n{path.read_text().strip()}")
    if cfg.instructions and cfg.instructions.strip():
        parts.append(f"Additional instructions:\n{cfg.instructions.strip()}")
    parts.append(RULES)
    return "\n\n".join(parts)


def format_transcript(segments: Sequence[TranscriptSegment]) -> str:
    """`[mm:ss] them|me: text`, with time measured from the first segment shown."""
    if not segments:
        return EMPTY_TRANSCRIPT
    origin = segments[0].start
    lines = []
    for s in segments:
        elapsed = max(0, int(s.start - origin))
        lines.append(f"[{elapsed // 60:02d}:{elapsed % 60:02d}] {label(s)}: {s.text}")
    return "\n".join(lines)


def build_user(
    segments: Sequence[TranscriptSegment],
    screen: ScreenImage | None,
    history: Sequence[str],
) -> str:
    sections = [f"<transcript>\n{format_transcript(segments)}\n</transcript>"]
    if screen is not None:
        if screen.image:
            sections.append(IMAGE_NOTE)
        elif screen.ocr_text and screen.ocr_text.strip():
            sections.append(f"<screen_text>\n{OCR_NOTE}\n{screen.ocr_text.strip()}\n</screen_text>")
    if history:
        numbered = "\n\n".join(f"{i}. {a}" for i, a in enumerate(history, 1))
        sections.append(f"<previous_answers>\n{numbered}\n</previous_answers>")
    sections.append(TASK)
    return "\n\n".join(sections)


def compose(
    cfg: AnswerConfig,
    segments: Sequence[TranscriptSegment],
    screen: ScreenImage | None,
    history: Sequence[str],
) -> Prompt:
    image = screen if screen is not None and screen.image else None
    return Prompt(system=build_system(cfg), user=build_user(segments, screen, history), image=image)
