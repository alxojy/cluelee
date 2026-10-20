from __future__ import annotations

import httpx
import pytest
from typer.testing import CliRunner

from cluelee.cli import app
from cluelee.llm.models import ModelsError, list_models

SECRET = "test-key"


@pytest.fixture(autouse=True)
def _keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GROQ", "OPENAI", "GEMINI"):
        monkeypatch.setenv(f"{name}_API_KEY", SECRET)


def client(handler: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(transport=handler)


def test_openai_compatible_lists_chat_models_with_header_key() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        data = [{"id": "llama-3"}, {"id": "whisper-large"}, {"id": "text-embedding-3"}]
        return httpx.Response(200, json={"data": data})

    assert list_models("groq", client=client(httpx.MockTransport(handle))) == ["groq/llama-3"]
    req = seen[0]
    assert req.url.host == "api.groq.com"
    assert req.headers["authorization"] == f"Bearer {SECRET}"
    assert SECRET not in str(req.url)


def test_gemini_uses_goog_header_and_filters_generate_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "models/gemini-2.5-flash",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/embedding-001",
                        "supportedGenerationMethods": ["embedContent"],
                    },
                ]
            },
        )

    assert list_models("gemini", client=client(httpx.MockTransport(handle))) == [
        "gemini/gemini-2.5-flash"
    ]
    assert seen[0].headers["x-goog-api-key"] == SECRET
    assert SECRET not in str(seen[0].url)


def test_http_error_hides_key() -> None:
    transport = httpx.MockTransport(lambda r: httpx.Response(401))
    with pytest.raises(ModelsError) as exc:
        list_models("openai", client=client(transport))
    assert "401" in str(exc.value) and SECRET not in str(exc.value)


def test_unsupported_and_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ModelsError):
        list_models("ollama")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("CLUELEE_SECRETS_FILE", "/nonexistent/secrets.ini")
    monkeypatch.setattr("cluelee.llm.models.get_secret", lambda p: (None, "missing"))
    with pytest.raises(ModelsError):
        list_models("groq")


def test_cli_models_command(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    seen: list[str] = []

    def fake(provider: str, api_base: str | None = None) -> list[str]:
        seen.append(provider)
        return ["groq/a", "groq/b"]

    monkeypatch.setattr("cluelee.llm.cli.list_models", fake)
    result = CliRunner().invoke(
        app, ["--config", str(tmp_path / "c.toml"), "llm", "models", "--provider", "groq"]
    )
    assert result.exit_code == 0, result.output
    assert seen == ["groq"] and "groq/a" in result.output
