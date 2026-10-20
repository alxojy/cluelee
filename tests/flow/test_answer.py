import asyncio

import pytest
from flow_helpers import make_flow, seg

from cluelee.config import AnswerConfig
from cluelee.core.fakes import FakeLLM, FakeScreen
from cluelee.core.types import AnswerChunk, Prompt, TriggerEvent

ANSWER = TriggerEvent("answer")


class LLMError(Exception):
    kind = "network"
    message = "cannot reach the provider"


async def test_streams_answer_into_overlay():
    flow, overlay = make_flow(segments=[seg("How would you reverse a linked list?")])
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    assert overlay.answer == "hello world"
    assert overlay.visible
    assert overlay.status == "Listening · test"
    assert flow.state == "idle"
    assert flow.session.history() == ("hello world",)


async def test_thinking_is_set_synchronously_before_any_await():
    flow, overlay = make_flow()
    flow.handle_trigger(ANSWER)
    # No await has happened: the loop has not run a single step of the answer yet.
    assert overlay.status == "Thinking…"
    assert overlay.visible
    assert flow.state == "thinking"
    assert overlay.calls == ["show", "set_status"]
    await flow.wait_idle()


async def test_prompt_contains_recent_transcript_only():
    llm = FakeLLM()
    old = seg("ancient history", start=-1000.0)
    flow, _ = make_flow(llm=llm, segments=[old, seg("what is a mutex?", start=105.0)])
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    user = llm.prompts[0].user
    assert "what is a mutex?" in user
    assert "ancient history" not in user


async def test_follow_up_carries_previous_answer():
    llm = FakeLLM(["use two pointers"])
    flow, _ = make_flow(llm=llm, segments=[seg("and its space complexity?")])
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    assert "use two pointers" not in llm.prompts[0].user
    assert "<previous_answers>" in llm.prompts[1].user
    assert "use two pointers" in llm.prompts[1].user


async def test_clear_resets_transcript_history_and_overlay():
    cleared: list[bool] = []
    flow, overlay = make_flow(clear=lambda: cleared.append(True))
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    flow.handle_trigger(TriggerEvent("clear"))
    await flow.wait_idle()
    assert cleared == [True]
    assert flow.session.history() == ()
    assert overlay.answer == ""
    assert overlay.status == "Listening · test"


class SlowLLM:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = 0
        self.calls = 0

    async def stream(self, prompt: Prompt):  # type: ignore[no-untyped-def]
        self.calls += 1
        n = self.calls
        yield AnswerChunk(f"first{n} ")
        self.started.set()
        try:
            await asyncio.sleep(10 if n == 1 else 0)
        except asyncio.CancelledError:
            self.cancelled += 1
            raise
        yield AnswerChunk(f"second{n}")
        yield AnswerChunk("", done=True)


async def test_new_trigger_cancels_in_flight_answer():
    llm = SlowLLM()
    flow, overlay = make_flow(llm=llm)
    flow.handle_trigger(ANSWER)
    await asyncio.wait_for(llm.started.wait(), 1)
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    assert llm.cancelled == 1
    assert overlay.answer == "first2 second2"
    assert "first1" not in overlay.answer
    assert flow.session.history() == ("first2 second2",)


async def test_llm_error_goes_to_status_line_and_next_trigger_works():
    llm = FakeLLM(error=LLMError())
    flow, overlay = make_flow(llm=llm)
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    assert overlay.status == "network error: cannot reach the provider"
    assert flow.state == "error"
    llm.error = None
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    assert overlay.answer == "fake answer"
    assert flow.state == "idle"


async def test_error_after_partial_answer_ends_the_answer():
    class Broken:
        async def stream(self, prompt: Prompt):  # type: ignore[no-untyped-def]
            yield AnswerChunk("part")
            raise LLMError()

    flow, overlay = make_flow(llm=Broken())
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    assert overlay.answer == "part"
    assert not overlay.answering
    assert overlay.status.startswith("network error")
    assert flow.session.history() == ()


async def test_screen_failure_is_reported_not_raised():
    class BadScreen(FakeScreen):
        async def capture(self):  # type: ignore[no-untyped-def]
            raise RuntimeError("capture exploded")

    flow, overlay = make_flow(screen=BadScreen())
    flow.handle_trigger(ANSWER)
    await flow.wait_idle()
    assert overlay.status == "error: capture exploded"


@pytest.mark.parametrize(
    ("action", "call"),
    [("toggle_overlay", "toggle"), ("scroll_up", "scroll_up"), ("scroll_down", "scroll_down")],
)
async def test_overlay_actions(action: str, call: str):
    flow, overlay = make_flow()
    flow.handle_trigger(TriggerEvent(action))  # type: ignore[arg-type]
    assert overlay.calls == [call]


async def test_toggle_transcript_reaches_overlay_that_supports_it():
    from cluelee.core.fakes import FakeOverlay

    class TranscriptOverlay(FakeOverlay):
        def toggle_transcript(self) -> None:
            self.calls.append("toggle_transcript")

    flow, overlay = make_flow(overlay=TranscriptOverlay())
    flow.handle_trigger(TriggerEvent("toggle_transcript"))
    assert overlay.calls == ["toggle_transcript"]


async def test_toggle_transcript_is_ignored_by_plain_overlay():
    flow, overlay = make_flow()
    flow.handle_trigger(TriggerEvent("toggle_transcript"))
    assert overlay.calls == []


async def test_quit_action_calls_back():
    quits: list[bool] = []
    flow, _ = make_flow()
    flow._on_quit = lambda: quits.append(True)
    flow.handle_trigger(TriggerEvent("quit"))
    assert quits == [True]


async def test_config_is_used_for_history_turns():
    flow, _ = make_flow(config=AnswerConfig(history_turns=1))
    for _ in range(3):
        flow.handle_trigger(ANSWER)
        await flow.wait_idle()
    assert len(flow.session.history()) == 1
