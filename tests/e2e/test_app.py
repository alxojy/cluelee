from e2e_helpers import Rig, wait_for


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
