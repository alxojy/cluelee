"""`cluelee doctor` checks for the LLM adapter."""

from __future__ import annotations

from cluelee.config import (
    KEYLESS_PROVIDERS,
    api_key_env_name,
    get_secret,
    load_config,
    provider_of,
)
from cluelee.core.types import DoctorCheck


def _api_key() -> tuple[bool, str]:
    model = load_config().llm.model
    provider = provider_of(model)
    if provider in KEYLESS_PROVIDERS:
        return True, f"{model}: no key required"
    _, source = get_secret(provider)
    if source == "missing":
        return False, (
            f"{model}: no key. Set {api_key_env_name(provider)} or run "
            f"`cluelee secrets set {provider}`"
        )
    return True, f"{model}: key found ({source})"


CHECKS = [DoctorCheck("llm api key", _api_key)]
