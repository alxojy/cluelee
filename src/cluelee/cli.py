"""Command line entry point. Feature packages plug in via `cluelee.<feature>.cli:app`
and `cluelee.<feature>.doctor:CHECKS`; this file never needs to change for them."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Annotated

import typer

from cluelee.config import (
    DEFAULT_CONFIG_PATH,
    ConfigError,
    Settings,
    load_config,
    provider_of,
    redacted_dump,
    set_secret,
)
from cluelee.core.types import DoctorCheck
from cluelee.logging import configure_logging

FEATURES = ("llm", "audio", "transcribe", "trigger", "overlay", "screen", "flow")

app = typer.Typer(help="Cluelee: live meeting assistant for macOS.", no_args_is_help=True)
config_app = typer.Typer(help="Inspect configuration.")
secrets_app = typer.Typer(help="Manage API keys in the macOS Keychain.")
app.add_typer(config_app, name="config")
app.add_typer(secrets_app, name="secrets")


def _optional_attr(module: str, attr: str) -> object | None:
    try:
        return getattr(importlib.import_module(module), attr, None)
    except ModuleNotFoundError as e:
        if e.name == module:
            return None
        raise


def _mount_features() -> None:
    for feature in FEATURES:
        sub = _optional_attr(f"cluelee.{feature}.cli", "app")
        if isinstance(sub, typer.Typer):
            app.add_typer(sub, name=feature)


def _doctor_checks() -> list[DoctorCheck]:
    checks: list[DoctorCheck] = []
    for feature in FEATURES:
        found = _optional_attr(f"cluelee.{feature}.doctor", "CHECKS")
        if isinstance(found, list):
            checks.extend(found)
    return checks


def _config_path(ctx: typer.Context) -> Path:
    return ctx.obj["config"]  # type: ignore[no-any-return]


def _load(ctx: typer.Context) -> Settings:
    path = _config_path(ctx)
    try:
        settings = load_config(path)
    except ConfigError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    if not path.exists():
        typer.echo(f"no config file at {path}; using defaults", err=True)
    return settings


@app.callback()
def main(
    ctx: typer.Context,
    config: Annotated[Path, typer.Option("--config", help="Path to config.toml")] = (
        DEFAULT_CONFIG_PATH
    ),
) -> None:
    configure_logging()
    ctx.obj = {"config": config}


@app.command()
def run(
    ctx: typer.Context,
    echo: Annotated[
        bool, typer.Option("--echo", help="Mirror status and streamed answers to stdout")
    ] = False,
) -> None:
    """Start the assistant."""
    settings = _load(ctx)
    from cluelee.app import run as run_app

    raise typer.Exit(run_app(settings, echo))


@app.command()
def stop() -> None:
    """Quit a running Cluelee."""
    from cluelee.app import send_stop

    if not send_stop():
        typer.echo("Cluelee is not running", err=True)
        raise typer.Exit(1)
    typer.echo("stop requested")


@config_app.command("show")
def config_show(ctx: typer.Context) -> None:
    """Print effective settings; API keys are shown only as set/missing."""
    settings = _load(ctx)
    typer.echo(json.dumps(redacted_dump(settings), indent=2))


@app.command()
def doctor(ctx: typer.Context) -> None:
    """Check configuration and the environment."""
    settings = _load(ctx)
    typer.echo(f"ok   config: valid (model {settings.llm.model})")
    failed = False
    for check in _doctor_checks():
        ok, detail = check.run()
        failed |= not ok
        typer.echo(f"{'ok  ' if ok else 'FAIL'} {check.name}: {detail}")
    if failed:
        raise typer.Exit(1)
    typer.echo("doctor: all checks passed")


@secrets_app.command("set")
def secrets_set(provider: str) -> None:
    """Store PROVIDER's API key in the Keychain (prompts without echo)."""
    value = typer.prompt(f"API key for {provider_of(provider)}", hide_input=True)
    set_secret(provider_of(provider), value)
    typer.echo(f"stored key for {provider_of(provider)} in the Keychain")


_mount_features()
