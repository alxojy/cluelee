"""List the chat models a configured key can use. Keys travel only in request headers."""

from __future__ import annotations

from typing import Any

import httpx

from cluelee.config import get_secret

# OpenAI-compatible `GET <base>/models` endpoints.
OPENAI_COMPATIBLE_BASES = {
    "openai": "https://api.openai.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}
GEMINI_MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"
SUPPORTED_PROVIDERS = (*OPENAI_COMPATIBLE_BASES, "gemini")

_NON_CHAT_MARKERS = (
    "embed",
    "whisper",
    "tts",
    "transcribe",
    "dall-e",
    "image",
    "moderation",
    "guard",
    "audio",
    "realtime",
    "rerank",
)


class ModelsError(Exception):
    """A listing failure with a message safe to show (never contains the key)."""


def _is_chat(model_id: str) -> bool:
    lowered = model_id.lower()
    return not any(m in lowered for m in _NON_CHAT_MARKERS)


def list_models(
    provider: str, *, api_base: str | None = None, client: httpx.Client | None = None
) -> list[str]:
    """Return sorted `<provider>/<model-id>` names usable with `llm.model`."""
    if provider not in SUPPORTED_PROVIDERS:
        raise ModelsError(
            f"Listing models is not supported for '{provider}'. "
            f"Supported: {', '.join(SUPPORTED_PROVIDERS)}."
        )
    key, _ = get_secret(provider)
    if not key:
        raise ModelsError(f"No API key for '{provider}'. Run `cluelee secrets set {provider}`.")
    if provider == "gemini":
        url = GEMINI_MODELS_URL
        headers = {"x-goog-api-key": key}
        params: dict[str, Any] = {"pageSize": 1000}
    else:
        url = f"{(api_base or OPENAI_COMPATIBLE_BASES[provider]).rstrip('/')}/models"
        headers = {"Authorization": f"Bearer {key}"}
        params = {}
    own = client is None
    http = client or httpx.Client(timeout=15)
    try:
        response = http.get(url, headers=headers, params=params)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPStatusError as e:
        # Never echo the exception: its text includes the URL, not the key, but stay strict.
        raise ModelsError(
            f"{provider}: listing models failed (HTTP {e.response.status_code})."
        ) from None
    except (httpx.HTTPError, ValueError):
        raise ModelsError(f"{provider}: cannot reach the provider to list models.") from None
    finally:
        if own:
            http.close()
    if provider == "gemini":
        ids = [
            str(m["name"]).removeprefix("models/")
            for m in payload.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
    else:
        ids = [str(m["id"]) for m in payload.get("data", [])]
    return sorted(f"{provider}/{i}" for i in ids if _is_chat(i))
