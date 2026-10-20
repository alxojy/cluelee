"""Per-session answer memory used for follow-up triggers."""

from __future__ import annotations

from collections import deque


class Session:
    """Keeps the last `history_turns` completed answers."""

    def __init__(self, history_turns: int = 3) -> None:
        self._answers: deque[str] = deque(maxlen=max(0, history_turns))

    def add(self, answer: str) -> None:
        if answer.strip():
            self._answers.append(answer.strip())

    def history(self) -> tuple[str, ...]:
        return tuple(self._answers)

    def clear(self) -> None:
        self._answers.clear()
