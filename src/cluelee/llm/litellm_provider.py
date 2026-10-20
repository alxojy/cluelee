"""`LLMProvider` backed by LiteLLM, which speaks every vendor behind one chat format."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any

import litellm
import structlog

from cluelee.config import Settings, get_secret, provider_of
from cluelee.core.types import AnswerChunk, Prompt
from cluelee.llm.capabilities import NO_VISION_WARNING, image_data_url, model_accepts_images
from cluelee.llm.errors import LLMError, describe, to_llm_error

# Providers whose hosted API always needs a key; others (ollama, bedrock, local servers)
# authenticate differently and are left to LiteLLM to reject.
KEYED_PROVIDERS = ("anthropic", "openai", "deepseek", "gemini", "openrouter")

log = structlog.get_logger()


class LiteLLMProvider:
    def __init__(self, settings: Settings):
        self._cfg = settings.llm
        self.warnings: list[str] = []

    def _messages(self, prompt: Prompt, model: str) -> list[dict[str, Any]]:
        user: Any = prompt.user
        if prompt.image is not None:
            if model_accepts_images(model, self._cfg.vision):
                user = [
                    {"type": "text", "text": prompt.user},
                    {"type": "image_url", "image_url": {"url": image_data_url(prompt.image)}},
                ]
            else:
                self.warnings.append(NO_VISION_WARNING)
                log.warning("llm.image_dropped", model=model, reason=NO_VISION_WARNING)
        return [
            {"role": "system", "content": prompt.system},
            {"role": "user", "content": user},
        ]

    def _kwargs(self, model: str, prompt: Prompt) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": self._messages(prompt, model),
            "stream": True,
            "max_tokens": self._cfg.max_tokens,
        }
        # Fallback models may live on another provider, so api_base only applies to the primary.
        if self._cfg.api_base and model == self._cfg.model:
            kwargs["api_base"] = self._cfg.api_base
        if self._cfg.reasoning_effort != "default":
            kwargs["reasoning_effort"] = self._cfg.reasoning_effort
        key, _ = get_secret(provider_of(model))
        if key:
            kwargs["api_key"] = key
        return kwargs

    async def _stream_model(self, model: str, prompt: Prompt) -> AsyncIterator[AnswerChunk]:
        """Yield chunks from one model. Errors before the first chunk are raised as LLMError
        with `started=False` semantics via `_Unstarted`."""
        stream: Any = None
        started = False
        provider = provider_of(model)
        explicit_base = bool(self._cfg.api_base) and model == self._cfg.model
        if (
            provider in KEYED_PROVIDERS
            and not explicit_base
            and get_secret(provider)[1] == "missing"
        ):
            raise _Unstarted(LLMError("auth", describe("auth", model)))
        try:
            try:
                async with asyncio.timeout(self._cfg.first_token_timeout_s):
                    kwargs = self._kwargs(model, prompt)
                    try:
                        stream = await litellm.acompletion(**kwargs)
                    except litellm.exceptions.UnsupportedParamsError:
                        if "reasoning_effort" not in kwargs:
                            raise
                        log.warning("llm.reasoning_effort_unsupported", model=model)
                        del kwargs["reasoning_effort"]
                        stream = await litellm.acompletion(**kwargs)
                    iterator = stream.__aiter__()
                    first = await _next_text(iterator)
            except BaseException as exc:
                if isinstance(exc, asyncio.CancelledError):
                    raise
                raise _Unstarted(to_llm_error(exc, model)) from exc
            chunk: str | None = first
            while chunk is not None:
                started = True
                if chunk:
                    yield AnswerChunk(chunk)
                try:
                    chunk = await asyncio.wait_for(
                        _next_text(iterator), timeout=self._cfg.idle_timeout_s
                    )
                except Exception as exc:
                    raise to_llm_error(exc, model) from None
            yield AnswerChunk("", done=True)
        finally:
            if stream is not None:
                aclose = getattr(stream, "aclose", None)
                if aclose is not None:
                    try:
                        await aclose()
                    except Exception:
                        log.debug("llm.close_failed", model=model, started=started)

    async def stream(self, prompt: Prompt) -> AsyncGenerator[AnswerChunk, None]:
        models = [self._cfg.model, *self._cfg.fallback_models]
        first_error: LLMError | None = None
        for model in models:
            try:
                async for chunk in self._stream_model(model, prompt):
                    yield chunk
                return
            except _Unstarted as e:
                log.warning(
                    "llm.model_failed",
                    model=model,
                    kind=e.error.kind,
                    cause=type(e.__cause__).__name__,
                )
                first_error = first_error or e.error
        assert first_error is not None
        raise first_error


class _Unstarted(Exception):
    """A model failed before any text reached the caller, so fallback is still safe."""

    def __init__(self, error: LLMError):
        super().__init__(error.message)
        self.error = error


async def _next_text(iterator: Any) -> str | None:
    """Next non-empty-or-final delta text, or None when the stream ends."""
    async for part in iterator:
        choices = getattr(part, "choices", None) or []
        if not choices:
            continue
        content = getattr(choices[0].delta, "content", None)
        if content:
            return str(content)
    return None
