"""`cluelee trigger ...` commands."""

from __future__ import annotations

from typing import Any

import typer

from cluelee.config import ConfigError, HotkeysConfig, load_config
from cluelee.core.ports import TriggerSource
from cluelee.core.types import TriggerAction, TriggerEvent
from cluelee.trigger.event_tap import AccessibilityError, DetectHook, EventTapTrigger

app = typer.Typer(help="Hotkey trigger tools.", no_args_is_help=True)


def _make_source(hotkeys: HotkeysConfig, on_detect: DetectHook) -> TriggerSource:
    return EventTapTrigger(hotkeys, on_detect)


def _wait() -> None:
    """Pump the main run loop (where the tap lives) until Ctrl-C."""
    import Quartz

    while True:
        Quartz.CFRunLoopRunInMode(Quartz.kCFRunLoopDefaultMode, 0.25, False)


@app.command("test")
def test(ctx: typer.Context) -> None:
    """Print each detected action with the key that fired it; Ctrl-C to stop."""
    obj: dict[str, Any] = ctx.obj or {}
    try:
        settings = load_config(obj.get("config"))
    except ConfigError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e

    def on_detect(key_name: str, action: TriggerAction) -> None:
        typer.echo(f"{action}  ({key_name})")

    def on_trigger(event: TriggerEvent) -> None:
        pass

    source = _make_source(settings.hotkeys, on_detect)
    try:
        source.start(on_trigger)
    except AccessibilityError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo("listening; press your hotkeys (Ctrl-C to stop)")
    try:
        _wait()
    except KeyboardInterrupt:
        pass
    finally:
        source.stop()


@app.callback()
def _group() -> None:
    """Hotkey trigger tools."""
