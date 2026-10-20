"""`cluelee transcribe listen | prefetch`."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import datetime
from typing import TextIO

import typer

from cluelee.audio.capture import build_audio_source
from cluelee.audio.permissions import CapturePermissionError
from cluelee.config import ConfigError, Settings, load_config
from cluelee.core.ports import AudioSource, Transcriber
from cluelee.transcribe.buffer import TranscriptBuffer, label
from cluelee.transcribe.engines import Engine, create_engine
from cluelee.transcribe.pipeline import SegmentTranscriber

app = typer.Typer(help="Live transcription.", no_args_is_help=True)

Runtime = tuple[AudioSource, Transcriber]


def build_engine(settings: Settings) -> Engine:
    t = settings.transcription
    return create_engine(t.engine, t.model, t.language)


def build_runtime(
    settings: Settings, on_error: Callable[[CapturePermissionError], None]
) -> Runtime:
    """Real capture + transcription; replaced in tests with fakes."""
    return build_audio_source(settings, on_error), SegmentTranscriber(build_engine(settings))


def _settings(ctx: typer.Context) -> Settings:
    try:
        return load_config(ctx.obj["config"])
    except ConfigError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e


async def run_listen(
    source: AudioSource,
    transcriber: Transcriber,
    buffer: TranscriptBuffer,
    out: TextIO,
    started: Callable[[], None] | None = None,
) -> None:
    """Print `[HH:MM:SS] them: text` lines until the transcriber's stream ends."""
    source.start(transcriber.feed)
    if started:
        started()
    try:
        async for segment in transcriber.segments():
            buffer.add(segment)
            now = datetime.now().strftime("%H:%M:%S")
            latency = time.monotonic() - segment.end
            print(f"[{now}] {label(segment)}: {segment.text}", file=out, flush=True)
            if latency >= 0 and latency < 60:
                print(f"           (+{latency:.1f}s after speech ended)", file=out, flush=True)
    finally:
        source.stop()


@app.command()
def listen(ctx: typer.Context) -> None:
    """Print the live transcript (them = system audio, me = microphone) until Ctrl-C."""
    settings = _settings(ctx)

    def warn(e: CapturePermissionError) -> None:
        typer.echo(f"warning: {e}", err=True)

    try:
        source, transcriber = build_runtime(settings, warn)
        buffer = TranscriptBuffer(settings.transcription.context_minutes)
        typer.echo("listening (Ctrl-C to stop)...", err=True)
        asyncio.run(run_listen(source, transcriber, buffer, typer.get_text_stream("stdout")))
    except CapturePermissionError as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    except KeyboardInterrupt:
        typer.echo("stopped", err=True)


@app.command()
def prefetch(
    ctx: typer.Context,
) -> None:
    """Download/load the configured model (and check cloud API keys)."""
    settings = _settings(ctx)
    try:
        engine = build_engine(settings)
        typer.echo(f"preparing {settings.transcription.engine}...", err=True)
        engine.prefetch()
    except Exception as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"ready: {settings.transcription.engine}")
