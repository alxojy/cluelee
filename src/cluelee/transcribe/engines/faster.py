"""Local CPU engine; needs the optional extra: `uv sync --extra cpu-whisper`."""

from __future__ import annotations

import asyncio
from typing import Any

import numpy as np
import numpy.typing as npt

DEFAULT_MODEL = "base"


class FasterWhisperEngine:
    def __init__(self, model: str | None = None, language: str | None = None) -> None:
        self.model = _short_name(model or DEFAULT_MODEL)
        self.language = language
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ModuleNotFoundError as e:
                raise RuntimeError(
                    "faster-whisper is not installed; run `uv sync --extra cpu-whisper`"
                ) from e
            self._model = WhisperModel(self.model, device="cpu", compute_type="int8")
        return self._model

    def _run(self, samples: npt.NDArray[np.float32]) -> str:
        segments, _ = self._load().transcribe(samples, language=self.language)
        return " ".join(s.text.strip() for s in segments).strip()

    async def transcribe(self, samples: npt.NDArray[np.float32]) -> str:
        return await asyncio.get_running_loop().run_in_executor(None, self._run, samples)

    def prefetch(self) -> None:
        self._load()


def _short_name(model: str) -> str:
    """Accept the mlx-style default (`mlx-community/whisper-small-mlx`) as `small`."""
    if model.startswith("mlx-community/whisper-") and model.endswith("-mlx"):
        return model[len("mlx-community/whisper-") : -len("-mlx")]
    return model
