"""Layered configuration: defaults -> TOML file -> CLUELEE_* env vars."""

from __future__ import annotations

import configparser
import contextvars
import os
import tomllib
from pathlib import Path
from typing import Any, Literal

import keyring
import keyring.errors
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "cluelee" / "config.toml"
KEYCHAIN_SERVICE = "cluelee"
ENGINES = ("mlx-whisper", "faster-whisper", "deepgram", "openai")
# Providers that need no API key.
KEYLESS_PROVIDERS = ("ollama",)

_config_path: contextvars.ContextVar[Path] = contextvars.ContextVar(
    "cluelee_config_path", default=DEFAULT_CONFIG_PATH
)


class ConfigError(Exception):
    """Invalid configuration; the message names the key, the bad value and accepted values."""


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


TriggerActionName = Literal[
    "answer",
    "toggle_overlay",
    "toggle_transcript",
    "clear",
    "scroll_up",
    "scroll_down",
    "quit",
    "none",
]


class LLMConfig(_Section):
    model: str = "anthropic/claude-sonnet-5-5"  # <provider>/<model-id>
    api_base: str | None = None
    max_tokens: int = 1024
    fallback_models: list[str] = []
    first_token_timeout_s: float = 15
    idle_timeout_s: float = 30
    vision: Literal["auto", "on", "off"] = "auto"
    # "default" sends nothing; otherwise passed to LiteLLM (dropped with a warning if unsupported).
    reasoning_effort: Literal["default", "none", "low", "medium", "high"] = "default"


class TranscriptionConfig(_Section):
    engine: Literal["mlx-whisper", "faster-whisper", "deepgram", "openai"] = "mlx-whisper"
    # Engine-specific model id; None picks the engine's default.
    model: str | None = None
    language: str | None = None
    context_minutes: float = 10


class AudioConfig(_Section):
    mic_enabled: bool = True
    mic_device: str | None = None  # None = system default input
    system_enabled: bool = True


class ChordsConfig(_Section):
    """Fallback chords per action; "" disables one."""

    answer: str = "cmd+enter"
    toggle_overlay: str = "cmd+backslash"
    toggle_transcript: str = "cmd+shift+t"
    clear: str = "cmd+shift+k"
    scroll_up: str = "cmd+up"
    scroll_down: str = "cmd+down"
    quit: str = "cmd+shift+q"


class HotkeysConfig(_Section):
    brightness_up: TriggerActionName = "answer"
    brightness_down: TriggerActionName = "toggle_overlay"
    swallow: bool = True
    debounce_ms: int = 250
    chords: ChordsConfig = ChordsConfig()


class OverlayConfig(_Section):
    opacity: float = Field(0.9, ge=0.1, le=1.0)
    width: int = 420
    max_height: int = 600
    font_size: int = 14
    click_through: bool = False
    level: Literal["floating", "screensaver"] = "screensaver"
    display: Literal["builtin", "main", "pointer"] = "builtin"


class ScreenConfig(_Section):
    mode: Literal["off", "image", "ocr", "auto"] = "auto"
    max_edge_px: int = 1568
    # In `auto` mode, providers whose models get OCR text instead of an image (slow vision).
    prefer_text_for: list[str] = ["groq"]


class AnswerConfig(_Section):
    # Built-in profile name (general, interview, sales, meeting) or a path to a Markdown file.
    profile: str = "general"
    context_file: Path | None = None
    instructions: str | None = None
    transcript_minutes: float = 5
    history_turns: int = 3


class AppConfig(_Section):
    launch_at_login: bool = False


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
    answer: AnswerConfig = AnswerConfig()
    app: AppConfig = AppConfig()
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
                "environment variable (e.g. GEMINI_API_KEY), secrets.ini, or "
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


SECRETS_FILE_NAME = "secrets.ini"


def secrets_file() -> Path | None:
    """`$CLUELEE_SECRETS_FILE`, else the nearest `secrets.ini` in the working directory or a
    parent (a git-ignored file in the repo), else `~/.config/cluelee/secrets.ini`."""
    override = os.environ.get("CLUELEE_SECRETS_FILE")
    if override:
        return Path(override).expanduser()
    for d in (Path.cwd(), *Path.cwd().parents):
        if (d / SECRETS_FILE_NAME).is_file():
            return d / SECRETS_FILE_NAME
    fallback = DEFAULT_CONFIG_PATH.parent / SECRETS_FILE_NAME
    return fallback if fallback.is_file() else None


def _file_secret(provider: str) -> str | None:
    path = secrets_file()
    if path is None or not path.is_file():
        return None
    parser = configparser.ConfigParser()
    try:
        parser.read(path)
    except configparser.Error as e:
        # The error text can echo file contents, so report only the location.
        line = getattr(e, "lineno", "?")
        raise ConfigError(f"{path} is not a valid INI file (line {line})") from None
    value = parser.get("keys", provider, fallback="").strip()
    return value or None


def get_secret(provider: str) -> tuple[str | None, str]:
    """Return (key, source) with source in {'env', 'file', 'keychain', 'missing'}.

    Precedence: env var, then secrets.ini, then the Keychain."""
    value = os.environ.get(api_key_env_name(provider))
    if value:
        return value, "env"
    value = _file_secret(provider)
    if value:
        return value, "file"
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
