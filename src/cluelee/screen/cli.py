"""`cluelee screen test`: save one capture and print its OCR text."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Annotated

import typer

from cluelee.core.ports import ScreenCapturer
from cluelee.screen.capture import SCKScreenCapturer
from cluelee.screen.ocr import extract_text

app = typer.Typer(help="Screen context tools.")


async def run_test(capturer: ScreenCapturer, out: Path) -> tuple[str, float, float] | None:
    """Capture once, write the JPEG to `out`; returns (ocr_text, capture_s, ocr_s)."""
    t0 = time.perf_counter()
    shot = await capturer.capture()
    t1 = time.perf_counter()
    if shot is None:
        return None
    out.write_bytes(shot.image)
    text = await extract_text(shot.image)
    return text, t1 - t0, time.perf_counter() - t1


@app.command("test")
def screen_test(
    out: Annotated[Path, typer.Option("--out", help="Where to write the capture (JPEG)")],
    max_edge: Annotated[int, typer.Option(help="Long edge limit in pixels")] = 1568,
) -> None:
    """Capture the display under the pointer, save it, and print the OCR text and timings."""
    result = asyncio.run(run_test(SCKScreenCapturer(max_edge), out))
    if result is None:
        typer.echo("no capture: grant Screen Recording to this terminal", err=True)
        raise typer.Exit(1)
    text, capture_s, ocr_s = result
    typer.echo(text)
    typer.echo(f"saved {out}; capture {capture_s * 1000:.0f} ms, ocr {ocr_s * 1000:.0f} ms")
