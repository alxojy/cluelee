import pytest
import structlog


@pytest.fixture(autouse=True)
def _fake_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for provider in ("ANTHROPIC", "OPENAI", "DEEPSEEK"):
        monkeypatch.setenv(f"{provider}_API_KEY", "test-key")


@pytest.fixture(autouse=True)
def _reset_structlog() -> None:
    # CLI tests call configure_logging(), which binds to a stderr that CliRunner later closes.
    structlog.reset_defaults()
