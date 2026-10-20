from __future__ import annotations

import asyncio
import json
import time

from aiohttp import web

from cluelee.config import Settings
from cluelee.core.types import Prompt
from cluelee.llm.litellm_provider import LiteLLMProvider


def sse(text: str) -> bytes:
    body = {
        "id": "x",
        "object": "chat.completion.chunk",
        "created": 0,
        "model": "m",
        "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}],
    }
    return f"data: {json.dumps(body)}\n\n".encode()


async def test_cancel_closes_connection_within_500ms() -> None:
    closed = asyncio.Event()

    async def handler(request: web.Request) -> web.StreamResponse:
        resp = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await resp.prepare(request)
        try:
            for i in range(100):
                await resp.write(sse(f"t{i} "))
                await asyncio.sleep(0.1)
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        finally:
            closed.set()
        return resp

    app = web.Application()
    app.router.add_post("/v1/chat/completions", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
    try:
        settings = Settings.model_validate(
            {"llm": {"model": "openai/m", "api_base": f"http://127.0.0.1:{port}/v1"}}
        )
        provider = LiteLLMProvider(settings)
        got: list[str] = []

        async def consume() -> None:
            async for chunk in provider.stream(Prompt(system="s", user="u")):
                got.append(chunk.text)

        task = asyncio.create_task(consume())
        while not got and not task.done():
            await asyncio.sleep(0.02)
        assert got, "stream produced nothing"
        t0 = time.monotonic()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        assert time.monotonic() - t0 < 0.5
        n = len(got)
        await asyncio.wait_for(closed.wait(), timeout=0.5)
        assert len(got) == n
    finally:
        await runner.cleanup()
