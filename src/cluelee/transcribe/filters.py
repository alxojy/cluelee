"""Post-processing: hallucination blocklist and mic/system echo de-duplication."""

from __future__ import annotations

import re
from collections import deque
from difflib import SequenceMatcher

from cluelee.core.types import TranscriptSegment

# Phrases whisper tends to invent on noise; only applied to short segments.
HALLUCINATIONS = frozenset(
    {
        "thank you",
        "thanks for watching",
        "thank you for watching",
        "thanks for watching!",
        "please subscribe",
        "subscribe to my channel",
        "you",
        "bye",
        "bye bye",
        "the end",
        "subtitles by the amara.org community",
    }
)
SHORT_WORDS = 6
ECHO_SIMILARITY = 0.8
ECHO_WINDOW_S = 5.0


def normalise(text: str) -> str:
    return re.sub(r"[^\w\s]", "", text.lower()).strip()


def is_hallucination(text: str) -> bool:
    norm = normalise(text)
    if not norm:
        return True
    return len(norm.split()) <= SHORT_WORDS and norm in {normalise(p) for p in HALLUCINATIONS}


class EchoFilter:
    """Drops `mic` segments that repeat a recent `system` segment (speaker bleed)."""

    def __init__(self, similarity: float = ECHO_SIMILARITY, window_s: float = ECHO_WINDOW_S):
        self._similarity = similarity
        self._window_s = window_s
        self._recent: deque[TranscriptSegment] = deque(maxlen=64)

    def remember(self, segment: TranscriptSegment) -> None:
        """Record a `system` segment that later `mic` segments are compared against."""
        self._recent.append(segment)

    def accept(self, segment: TranscriptSegment) -> bool:
        if segment.channel == "system":
            self.remember(segment)
            return True
        text = normalise(segment.text)
        for other in self._recent:
            if abs(segment.end - other.end) > self._window_s:
                continue
            if SequenceMatcher(None, text, normalise(other.text)).ratio() >= self._similarity:
                return False
        return True
