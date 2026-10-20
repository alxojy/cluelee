"""Layered configuration: defaults -> TOML file -> CLUELEE_* env vars."""

from __future__ import annotations

import contextvars
import os
import tomllib
from pathlib import Path
from typing import Any, Literal

import keyring
import keyring.errors
from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "cluelee" / "config.toml"
KEYCHAIN_SERVICE = "cluelee"
ENGINES = ("mlx-whisper", "faster-whisper")
# Providers that need no API key.
KEYLESS_PROVIDERS = ("ollama",)

_config_path: contextvars.ContextVar[Path] = contextvars.ContextVar(
    "cluelee_config_path", default=DEFAULT_CONFIG_PATH
)


class ConfigError(Exception):
    """Invalid configuration; the message names the key, the bad value and accepted values."""


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LLMConfig(_Section):
    model: str = "anthropic/claude-sonnet-5-5"  # <provider>/<model-id>
    api_base: str | None = None
    max_tokens: int = 1024
    system_prompt: str = (
        "You are a discreet real-time meeting assistant. Using the transcript, answer "
        "the most recent question or give the most useful next thing to say. Be brief."
    )


class TranscriptionConfig(_Section):
    engine: Literal["mlx-whisper", "faster-whisper"] = "mlx-whisper"
    model: str = "mlx-community/whisper-small-mlx"
    language: str | None = None


class AudioConfig(_Section):
    capture_mic: bool = True
    capture_system: bool = True


class HotkeysConfig(_Section):
    answer: str = "brightness_up"
    toggle_overlay: str = "brightness_down"
    clear: str = "cmd+shift+backspace"
    scroll_up: str = "cmd+shift+up"
    scroll_down: str = "cmd+shift+down"
    quit: str = "cmd+shift+q"


class OverlayConfig(_Section):
    opacity: float = 0.9
    width: int = 420
    font_size: int = 14
    hide_from_capture: bool = True


class ScreenConfig(_Section):
    include_screenshot: bool = False


class PrivacyConfig(_Section):
    save_sessions: bool = False


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CLUELEE_", env_nested_delimiter="__", extra="forbid"
    )

    llm: LLMConfig = LLMConfig()
    transcription: TranscriptionConfig = TranscriptionConfig()
    audio: AudioConfig = AudioConfig()
    hotkeys: HotkeysConfig = HotkeysConfig()
    overlay: OverlayConfig = OverlayConfig()
    screen: ScreenConfig = ScreenConfig()
    privacy: PrivacyConfig = PrivacyConfig()

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        toml = TomlConfigSettingsSource(settings_cls, toml_file=_config_path.get())
        return (init_settings, env_settings, toml)


def _find_api_keys(data: object, prefix: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}{key}"
            if key == "api_key":
                found.append(path)
            found.extend(_find_api_keys(value, f"{path}."))
    return found


def _format_validation_error(err: ValidationError) -> str:
    lines = []
    for e in err.errors():
        key = ".".join(str(p) for p in e["loc"])
        if key == "transcription.engine":
            msg = f"supported engines: {', '.join(ENGINES)}"
        else:
            msg = e["msg"]
        lines.append(f"invalid config: {key} = {e.get('input')!r}: {msg}")
    return "\n".join(lines)


def load_config(path: Path | None = None) -> Settings:
    """Resolve the effective settings, raising ConfigError on any problem."""
    path = path or DEFAULT_CONFIG_PATH
    if path.exists():
        try:
            raw = tomllib.loads(path.read_text())
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"invalid config: {path} is not valid TOML: {e}") from e
        for key in _find_api_keys(raw):
            raise ConfigError(
                f"{path}: '{key}' is not allowed in the config file. Set the provider's "
                "environment variable (e.g. ANTHROPIC_API_KEY) or run "
                "`cluelee secrets set <provider>` instead."
            )
    token = _config_path.set(path)
    try:
        return Settings()
    except ValidationError as e:
        raise ConfigError(_format_validation_error(e)) from e
    finally:
        _config_path.reset(token)


def provider_of(model: str) -> str:
    return model.split("/", 1)[0].lower()


def api_key_env_name(provider: str) -> str:
    return f"{provider.upper().replace('-', '_')}_API_KEY"


def get_secret(provider: str) -> tuple[str | None, str]:
    """Return (key, source) with source in {'env', 'keychain', 'missing'}; env wins."""
    value = os.environ.get(api_key_env_name(provider))
    if value:
        return value, "env"
    try:
        value = keyring.get_password(KEYCHAIN_SERVICE, provider)
    except keyring.errors.KeyringError:
        value = None
    if value:
        return value, "keychain"
    return None, "missing"


def set_secret(provider: str, value: str) -> None:
    keyring.set_password(KEYCHAIN_SERVICE, provider, value)


def secret_status(settings: Settings) -> str:
    """Redacted description of the API key for the configured model."""
    provider = provider_of(settings.llm.model)
    if provider in KEYLESS_PROVIDERS:
        return "not required"
    _, source = get_secret(provider)
    return "missing" if source == "missing" else f"set ({source})"


def redacted_dump(settings: Settings) -> dict[str, Any]:
    data = settings.model_dump()
    data["llm"]["api_key"] = secret_status(settings)
    return data
