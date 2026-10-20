"""Local Apple-Silicon engine (default)."""

from __future__ import annotations

import asyncio
from typing import Any

import numpy as np
import numpy.typing as npt

DEFAULT_MODEL = "mlx-community/whisper-base-mlx"


class MlxWhisperEngine:
    def __init__(self, model: str | None = None, language: str | None = None) -> None:
        self.model = model or DEFAULT_MODEL
        self.language = language

    def _run(self, samples: npt.NDArray[np.float32]) -> str:
        import mlx_whisper

        kwargs: dict[str, Any] = {"path_or_hf_repo": self.model, "verbose": None}
        if self.language:
            kwargs["language"] = self.language
        result = mlx_whisper.transcribe(samples, **kwargs)
        return str(result.get("text", "")).strip()

    async def transcribe(self, samples: npt.NDArray[np.float32]) -> str:
        return await asyncio.get_running_loop().run_in_executor(None, self._run, samples)

    def prefetch(self) -> None:
        from huggingface_hub import snapshot_download

        snapshot_download(self.model)
