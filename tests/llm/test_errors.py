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


GROQ_429 = (
    "GroqException - Rate limit reached for model `qwen/qwen3.8-27b` in organization `org_x` "
    "service tier `on_demand` on tokens per minute (TPM): Limit 6000, Used 5900. Please try "
    "again in 3s. Need more tokens? Upgrade to Dev Tier today at "
    "https://console.groq.com/settings/billing"
)


def test_groq_429_is_rate_limit_not_billing() -> None:
    exc = litellm.exceptions.RateLimitError(GROQ_429, "groq", "groq/qwen/qwen3.8-27b")
    assert to_llm_error(exc, "groq/qwen/qwen3.8-27b").kind == "rate_limit"


def test_openai_no_credits_is_billing() -> None:
    exc = litellm.exceptions.RateLimitError(
        "You exceeded your current quota, please check your plan and billing details. "
        "insufficient_quota: no credits remaining",
        "openai",
        "openai/gpt-5",
    )
    assert to_llm_error(exc, "openai/gpt-5").kind == "billing"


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
