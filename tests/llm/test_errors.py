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
        case _:
            return RuntimeError(msg)


@pytest.mark.parametrize(
    "kind", ["auth", "rate_limit", "context_too_long", "network", "timeout", "other"]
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
