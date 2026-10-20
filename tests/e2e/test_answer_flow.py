"""Headless end to end: fake audio -> transcript -> trigger -> fake LLM -> fake overlay."""

import asyncio
import threading

from e2e_helpers import Rig, recent, wait_for

from cluelee.core.fakes import FakeLLM
from cluelee.core.types import AnswerChunk, Prompt


def test_transcript_question_is_answered_in_overlay():
    segs = [recent("Thanks for joining."), recent("How would you reverse a linked list?", age=3)]
    with Rig(segs) as rig:
        wait_for(lambda: len(rig.app.buffer.snapshot()) == 2)
        rig.trigger.fire("answer")
        wait_for(lambda: rig.overlay.answer == "use two pointers" and not rig.overlay.answering)
        prompt = rig.llm.prompts[0]  # type: ignore[attr-defined]
        assert "them: How would you reverse a linked list?" in prompt.user
        assert rig.overlay.visible
        assert rig.overlay.status.startswith("Listening · ")
        assert rig.screen.captures == 1


def test_clear_empties_transcript_history_and_overlay():
    with Rig([recent("old meeting")]) as rig:
        wait_for(lambda: len(rig.app.buffer.snapshot()) == 1)
        rig.trigger.fire("answer")
        wait_for(lambda: rig.overlay.answer != "")
        rig.trigger.fire("clear")
        wait_for(lambda: rig.overlay.answer == "")
        assert rig.app.buffer.snapshot() == ()
        rig.trigger.fire("answer")
        wait_for(lambda: len(rig.llm.prompts) == 2)  # type: ignore[attr-defined]
        second = rig.llm.prompts[1].user  # type: ignore[attr-defined]
        assert "old meeting" not in second
        assert "<previous_answers>" not in second


def test_llm_error_is_shown_and_next_trigger_works():
    class Boom(Exception):
        kind = "network"
        message = "cannot reach the provider"

    llm = FakeLLM(error=Boom())
    with Rig(llm=llm) as rig:
        rig.trigger.fire("answer")
        wait_for(lambda: rig.overlay.status == "network error: cannot reach the provider")
        llm.error = None
        rig.trigger.fire("answer")
        wait_for(lambda: rig.overlay.answer == "fake answer")


def test_double_press_streams_only_the_second_answer():
    release = threading.Event()
    started = threading.Event()

    class TwoSpeed:
        def __init__(self) -> None:
            self.calls = 0

        async def stream(self, prompt: Prompt):  # type: ignore[no-untyped-def]
            self.calls += 1
            n = self.calls
            yield AnswerChunk(f"A{n}-start ")
            if n == 1:
                started.set()
                await asyncio.get_running_loop().run_in_executor(None, release.wait, 5)
                await asyncio.sleep(10)  # cancelled before this ends
            yield AnswerChunk(f"A{n}-end")
            yield AnswerChunk("", done=True)

    with Rig(llm=TwoSpeed()) as rig:
        rig.trigger.fire("answer")
        assert started.wait(3)
        rig.trigger.fire("answer")
        wait_for(lambda: rig.overlay.answer == "A2-start A2-end" and not rig.overlay.answering)
        release.set()
        assert "A1-end" not in rig.overlay.answer
