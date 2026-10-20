"""Deepgram cloud engine over its websocket API (one short connection per closed segment)."""

from __future__ import annotations

import json
import os
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urlencode

import numpy as np
import numpy.typing as npt

DEFAULT_MODEL = "nova-3"
URL = "wss://api.deepgram.com/v1/listen"

Connect = Callable[[str, dict[str, str]], Awaitable[Any]]


async def _connect(url: str, headers: dict[str, str]) -> Any:
    import websockets

    return await websockets.connect(url, additional_headers=headers)


class DeepgramEngine:
    def __init__(
        self,
        model: str | None = None,
        language: str | None = None,
        api_key: str | None = None,
        connect: Connect = _connect,
    ) -> None:
        self.model = model if model and "/" not in model else DEFAULT_MODEL
        self.language = language
        self._api_key = api_key
        self._connect = connect

    def _key(self) -> str:
        key = self._api_key or os.environ.get("DEEPGRAM_API_KEY")
        if not key:
            raise RuntimeError("DEEPGRAM_API_KEY is not set (needed by transcription.engine)")
        return key

    def _url(self) -> str:
        params = {
            "model": self.model,
            "encoding": "linear16",
            "sample_rate": "16000",
            "channels": "1",
            "interim_results": "false",
            "smart_format": "true",
        }
        if self.language:
            params["language"] = self.language
        return f"{URL}?{urlencode(params)}"

    async def transcribe(self, samples: npt.NDArray[np.float32]) -> str:
        pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes()
        ws = await self._connect(self._url(), {"Authorization": f"Token {self._key()}"})
        parts: list[str] = []
        try:
            await ws.send(pcm)
            await ws.send(json.dumps({"type": "CloseStream"}))
            async for message in ws:
                if isinstance(message, bytes):
                    continue
                data = json.loads(message)
                if data.get("type") == "Results" and data.get("is_final", True):
                    alts = data.get("channel", {}).get("alternatives", [])
                    if alts and alts[0].get("transcript"):
                        parts.append(alts[0]["transcript"])
        finally:
            await ws.close()
        return " ".join(parts).strip()

    def prefetch(self) -> None:
        self._key()
