"""Speech-to-text engines. Register a new one by adding it to `ENGINES`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

import numpy as np
import numpy.typing as npt


class Engine(Protocol):
    """Turns one closed 16 kHz mono speech segment into text."""

    async def transcribe(self, samples: npt.NDArray[np.float32]) -> str: ...

    def prefetch(self) -> None:
        """Download/load whatever the engine needs (no-op for cloud engines)."""
        ...


EngineFactory = Callable[[str | None, str | None], Engine]  # (model, language) -> Engine


def _mlx(model: str | None, language: str | None) -> Engine:
    from cluelee.transcribe.engines.mlx import MlxWhisperEngine

    return MlxWhisperEngine(model, language)


def _faster(model: str | None, language: str | None) -> Engine:
    from cluelee.transcribe.engines.faster import FasterWhisperEngine

    return FasterWhisperEngine(model, language)


def _deepgram(model: str | None, language: str | None) -> Engine:
    from cluelee.transcribe.engines.deepgram import DeepgramEngine

    return DeepgramEngine(model, language)


def _openai(model: str | None, language: str | None) -> Engine:
    from cluelee.transcribe.engines.openai import OpenAIEngine

    return OpenAIEngine(model, language)


ENGINES: dict[str, EngineFactory] = {
    "mlx-whisper": _mlx,
    "faster-whisper": _faster,
    "deepgram": _deepgram,
    "openai": _openai,
}


def create_engine(name: str, model: str | None, language: str | None = None) -> Engine:
    try:
        factory = ENGINES[name]
    except KeyError:
        raise ValueError(
            f"unknown transcription engine {name!r}; supported engines: {', '.join(ENGINES)}"
        ) from None
    return factory(model, language)
