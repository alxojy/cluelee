"""OpenAI cloud engine: posts each closed segment as a WAV to the transcription endpoint."""

from __future__ import annotations

import asyncio
import io
import json
import os
import uuid
import wave
from collections.abc import Callable
from urllib.request import Request, urlopen

import numpy as np
import numpy.typing as npt

DEFAULT_MODEL = "gpt-4o-mini-transcribe"
URL = "https://api.openai.com/v1/audio/transcriptions"

# (url, headers, body) -> response bytes; swapped out in tests.
Post = Callable[[str, dict[str, str], bytes], bytes]


def _post(url: str, headers: dict[str, str], body: bytes) -> bytes:
    with urlopen(Request(url, data=body, headers=headers), timeout=30) as resp:  # noqa: S310
        data: bytes = resp.read()
    return data


def wav_bytes(samples: npt.NDArray[np.float32]) -> bytes:
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class OpenAIEngine:
    def __init__(
        self,
        model: str | None = None,
        language: str | None = None,
        api_key: str | None = None,
        post: Post = _post,
    ) -> None:
        self.model = model if model and "/" not in model else DEFAULT_MODEL
        self.language = language
        self._api_key = api_key
        self._post = post

    def _key(self) -> str:
        key = self._api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set (needed by transcription.engine)")
        return key

    def _request(self, samples: npt.NDArray[np.float32]) -> str:
        fields = {"model": self.model, "response_format": "json"}
        if self.language:
            fields["language"] = self.language
        boundary = uuid.uuid4().hex
        out = io.BytesIO()
        for name, value in fields.items():
            out.write(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n".encode()
            )
        out.write(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                'filename="segment.wav"\r\nContent-Type: audio/wav\r\n\r\n'
            ).encode()
        )
        out.write(wav_bytes(samples))
        out.write(f"\r\n--{boundary}--\r\n".encode())
        headers = {
            "Authorization": f"Bearer {self._key()}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        }
        raw = self._post(URL, headers, out.getvalue())
        return str(json.loads(raw).get("text", "")).strip()

    async def transcribe(self, samples: npt.NDArray[np.float32]) -> str:
        return await asyncio.get_running_loop().run_in_executor(None, self._request, samples)

    def prefetch(self) -> None:
        self._key()
