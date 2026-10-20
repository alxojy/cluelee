"""`cluelee llm ...` commands."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from cluelee.config import DEFAULT_CONFIG_PATH, ConfigError, Settings, load_config, provider_of
from cluelee.core.ports import LLMProvider
from cluelee.core.types import Prompt, ScreenImage
from cluelee.llm.errors import LLMError
from cluelee.llm.litellm_provider import LiteLLMProvider
from cluelee.llm.models import ModelsError, list_models

app = typer.Typer(help="LLM provider tools.", no_args_is_help=True)

TEST_SYSTEM = "You are a concise assistant."
TEST_PROMPT = "Reply with one short sentence confirming you can hear me."


def _load_image(path: Path) -> ScreenImage:
    data = path.read_bytes()
    # Dimensions only drive resize gating; read them via ImageIO.
    import Quartz

    source = Quartz.CGImageSourceCreateWithData(Quartz.CFDataCreate(None, data, len(data)), None)
    props = Quartz.CGImageSourceCopyPropertiesAtIndex(source, 0, None) if source else None
    width = int(props.get("PixelWidth", 0)) if props else 0
    height = int(props.get("PixelHeight", 0)) if props else 0
    return ScreenImage(image=data, width=width, height=height, display_id=0)


async def run_test(provider: LLMProvider, prompt: Prompt) -> None:
    async for chunk in provider.stream(prompt):
        if chunk.text:
            typer.echo(chunk.text, nl=False)
    typer.echo()


def make_provider(settings: Settings) -> LLMProvider:
    return LiteLLMProvider(settings)


@app.command("test")
def test(
    ctx: typer.Context,
    model: Annotated[str | None, typer.Option("--model", help="Override llm.model")] = None,
    image: Annotated[Path | None, typer.Option("--image", help="Attach an image")] = None,
) -> None:
    """Send a one-line prompt to the configured model and stream the reply."""
    path = (ctx.obj or {}).get("config", DEFAULT_CONFIG_PATH)
    try:
        settings = load_config(path)
    except ConfigError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    if model:
        settings.llm.model = model
    prompt = Prompt(
        system=TEST_SYSTEM,
        user=TEST_PROMPT,
        image=_load_image(image) if image else None,
    )
    provider = make_provider(settings)
    try:
        asyncio.run(run_test(provider, prompt))
    except LLMError as e:
        typer.echo(f"error ({e.kind}): {e.message}", err=True)
        raise typer.Exit(1) from e
    finally:
        for warning in getattr(provider, "warnings", []):
            typer.echo(f"warning: {warning}", err=True)


@app.command("models")
def models(
    ctx: typer.Context,
    provider: Annotated[
        str | None, typer.Option("--provider", help="Provider (default: from llm.model)")
    ] = None,
) -> None:
    """List chat models available to the configured key."""
    path = (ctx.obj or {}).get("config", DEFAULT_CONFIG_PATH)
    try:
        settings = load_config(path)
    except ConfigError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    name = (provider or provider_of(settings.llm.model)).lower()
    api_base = settings.llm.api_base if name == provider_of(settings.llm.model) else None
    try:
        names = list_models(name, api_base=api_base)
    except ModelsError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    for n in names:
        typer.echo(n)
