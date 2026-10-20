from __future__ import annotations

import litellm
import pytest

from cluelee.llm.errors import ErrorKind, LLMError, to_llm_error

SECRET = "sk-super-secret-key"
MODEL = "anthropic/claude-sonnet-5-5"


def build(kind: str) -> BaseException:
    msg = f"boom {SECRET}"
    match kind:
        case "auth":
            return litellm.exceptions.AuthenticationError(msg, "anthropic", MODEL)
        case "rate_limit":
            return litellm.exceptions.RateLimitError(msg, "anthropic", MODEL)
        case "context_too_long":
            return litellm.exceptions.ContextWindowExceededError(msg, MODEL, "anthropic")
        case "network":
            return litellm.exceptions.APIConnectionError(msg, "anthropic", MODEL)
        case "timeout":
            return litellm.exceptions.Timeout(msg, MODEL, "anthropic")
        case "model_not_found":
            return litellm.exceptions.NotFoundError(msg, MODEL, "anthropic")
        case "unavailable":
            return litellm.exceptions.ServiceUnavailableError(msg, "anthropic", MODEL)
        case "billing":
            return litellm.exceptions.RateLimitError(
                f"insufficient_quota: no credits remaining {SECRET}", "openai", MODEL
            )
        case _:
            return RuntimeError(msg)


@pytest.mark.parametrize(
    "kind",
    [
        "auth",
        "rate_limit",
        "context_too_long",
        "network",
        "timeout",
        "model_not_found",
        "unavailable",
        "billing",
        "other",
    ],
)
def test_mapping_and_no_secret_leak(kind: ErrorKind) -> None:
    err = to_llm_error(build(kind), MODEL)
    assert isinstance(err, LLMError)
    assert err.kind == kind
    assert MODEL in err.message
    assert SECRET not in err.message and SECRET not in str(err)


def test_asyncio_timeout_is_timeout() -> None:
    assert to_llm_error(TimeoutError(), MODEL).kind == "timeout"


def test_auth_message_names_env_var_and_secrets_command() -> None:
    msg = to_llm_error(build("auth"), MODEL).message
    assert "ANTHROPIC_API_KEY" in msg
    assert "cluelee secrets set anthropic" in msg


def test_midstream_fallback_503_is_unavailable() -> None:
    original = litellm.exceptions.ServiceUnavailableError("x", "anthropic", MODEL)
    exc = litellm.exceptions.MidStreamFallbackError(
        "x", MODEL, "anthropic", original_exception=original
    )
    assert to_llm_error(exc, MODEL).kind == "unavailable"


def test_new_kind_messages() -> None:
    assert "cluelee llm models" in to_llm_error(build("model_not_found"), MODEL).message
    assert "fallback_models" in to_llm_error(build("unavailable"), MODEL).message
    assert "credits" in to_llm_error(build("billing"), MODEL).message
