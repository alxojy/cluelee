"""Typed LLM failures. Messages come from config, never from raw exception text, because
provider exceptions can echo request headers or keys."""

from __future__ import annotations

import asyncio
from typing import Literal

import litellm.exceptions as lx

from cluelee.config import api_key_env_name, provider_of

ErrorKind = Literal[
    "auth",
    "rate_limit",
    "context_too_long",
    "network",
    "timeout",
    "model_not_found",
    "unavailable",
    "billing",
    "other",
]

# Substrings that mark a provider's "out of credits" rate-limit response. Matched against the
# exception text only; the text itself is never shown. Plain rate limits (HTTP 429) often
# mention "billing" or "upgrade" (e.g. Groq's tier hint), so those words are not markers.
_BILLING_MARKERS = (
    "insufficient_quota",
    "no credits",
    "credits remaining",
    "out of credits",
    "exceeded your current quota",
    "credit balance",
)


class LLMError(Exception):
    def __init__(self, kind: ErrorKind, message: str):
        super().__init__(message)
        self.kind: ErrorKind = kind
        self.message = message


def classify(exc: BaseException) -> ErrorKind:
    # A mid-stream fallback wraps the real failure; classify that instead.
    if isinstance(exc, lx.MidStreamFallbackError):
        original = exc.original_exception
        if original is not None and not isinstance(original, lx.MidStreamFallbackError):
            return classify(original)
        return "unavailable"
    # ContextWindowExceededError subclasses BadRequestError, so test it first.
    if isinstance(exc, lx.ContextWindowExceededError):
        return "context_too_long"
    if isinstance(exc, lx.AuthenticationError):
        return "auth"
    if isinstance(exc, lx.RateLimitError):
        text = str(exc).lower()
        return "billing" if any(m in text for m in _BILLING_MARKERS) else "rate_limit"
    if isinstance(exc, lx.NotFoundError):
        return "model_not_found"
    if isinstance(exc, lx.ServiceUnavailableError):
        return "unavailable"
    if isinstance(exc, lx.Timeout | asyncio.TimeoutError):
        return "timeout"
    if isinstance(exc, lx.APIConnectionError):
        return "network"
    return "other"


def describe(kind: ErrorKind, model: str) -> str:
    provider = provider_of(model)
    match kind:
        case "auth":
            return (
                f"{model}: authentication failed. Set {api_key_env_name(provider)} or run "
                f"`cluelee secrets set {provider}`."
            )
        case "rate_limit":
            return f"{model}: rate limited. Wait a moment, or add a model to llm.fallback_models."
        case "context_too_long":
            return f"{model}: the prompt is too long for this model. Use a larger-context model."
        case "network":
            return f"{model}: cannot reach the provider. Check your network and llm.api_base."
        case "model_not_found":
            return (
                f"{model}: model not found or deprecated. Run `cluelee llm models` to list "
                "the models available to your key."
            )
        case "unavailable":
            return f"{model}: provider overloaded, try again or set llm.fallback_models."
        case "billing":
            return f"{model}: no credits remaining. Add credits at the provider."
        case "timeout":
            return (
                f"{model}: timed out. Raise llm.first_token_timeout_s or add llm.fallback_models."
            )
        case _:
            return f"{model}: the request failed. Run with logging enabled for details."


def to_llm_error(exc: BaseException, model: str) -> LLMError:
    if isinstance(exc, LLMError):
        return exc
    kind = classify(exc)
    return LLMError(kind, describe(kind, model))
