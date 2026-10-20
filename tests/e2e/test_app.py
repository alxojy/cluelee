from e2e_helpers import Rig, recent, wait_for


def test_app_starts_answers_and_shuts_down_cleanly():
    with Rig() as rig:
        assert rig.trigger.running
        assert rig.audio.running
        assert rig.overlay.visible
        assert rig.overlay.status == "Listening · anthropic/claude-sonnet-5-5"
        rig.trigger.fire("answer")
        wait_for(lambda: rig.overlay.answer == "use two pointers")
    assert not rig.trigger.running
    assert not rig.audio.running
    assert not rig.overlay.visible
    assert not rig.app._thread.is_alive()  # type: ignore[union-attr]


def test_stop_is_idempotent():
    rig = Rig()
    rig.app.start()
    rig.app.stop()
    rig.app.stop()


def test_quit_chord_stops_the_main_loop():
    with Rig() as rig:
        rig.trigger.fire("quit")
        assert rig.stops == [True]


def test_audio_start_failure_keeps_hotkeys_alive():
    from cluelee.audio.permissions import CapturePermissionError

    rig = Rig()

    def boom(_: object) -> None:
        raise CapturePermissionError("microphone", "no mic")

    rig.audio.start = boom  # type: ignore[method-assign]
    with rig:
        assert rig.trigger.running
        assert rig.overlay.status == "audio error: no mic"


def test_stop_leaves_no_transcription_task_running():
    rig = Rig()
    rig.app.start()
    consumer = rig.app._consumer
    assert consumer is not None and not consumer.done()
    order: list[str] = []
    real_stop = rig.audio.stop

    def audio_stop() -> None:
        order.append(f"audio_stop consumer_done={consumer.done()}")
        real_stop()

    rig.audio.stop = audio_stop  # type: ignore[method-assign]
    rig.app.stop()
    assert consumer.done()
    assert order == ["audio_stop consumer_done=False"]  # sources stop first, then the consumer
    assert not rig.app._thread.is_alive()  # type: ignore[union-attr]


def test_segments_reach_overlay_transcript_and_clear():
    from cluelee.core.fakes import FakeOverlay

    class TranscriptOverlay(FakeOverlay):
        def __init__(self) -> None:
            super().__init__()
            self.lines: list[tuple[str, str]] = []

        def add_transcript(self, who: str, text: str) -> None:
            self.lines.append((who, text))

        def clear_transcript(self) -> None:
            self.lines.clear()

    rig = Rig([recent("hello there"), recent("hi", channel="mic")])
    rig.overlay = TranscriptOverlay()
    rig.app.ports.overlay = rig.overlay
    with rig:
        wait_for(lambda: len(rig.overlay.lines) == 2)
        assert rig.overlay.lines == [("them", "hello there"), ("me", "hi")]
        rig.trigger.fire("clear")
        wait_for(lambda: rig.overlay.lines == [])
        assert rig.app.buffer.snapshot() == ()
