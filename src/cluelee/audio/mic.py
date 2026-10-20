"""Microphone capture with an AVAudioEngine input tap.

Needs the Microphone permission, checked (and requested) only when the mic is enabled.
The engine is rebuilt when the audio configuration changes (e.g. AirPods connect).
"""

from __future__ import annotations

import ctypes
import ctypes.util
import struct
from collections.abc import Callable
from typing import Any

import AVFoundation as av
import numpy as np
import structlog
from Foundation import NSNotificationCenter

from cluelee.audio.permissions import require_microphone
from cluelee.audio.resample import StreamResampler
from cluelee.core.types import AudioFrames

log = structlog.get_logger()

TAP_BUFFER = 4096
_K_CURRENT_DEVICE = 2000  # kAudioOutputUnitProperty_CurrentDevice


def _find_device_id(name: str) -> int:
    """Resolve an input device by (case-insensitive substring of) its name via Core Audio."""
    ca = ctypes.CDLL(ctypes.util.find_library("CoreAudio"))
    cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
    cf.CFStringGetCString.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.c_long,
        ctypes.c_uint32,
    ]
    cf.CFRelease.argtypes = [ctypes.c_void_p]

    def fourcc(s: str) -> int:
        return int(struct.unpack(">I", s.encode())[0])

    def address(selector: str) -> ctypes.Array[ctypes.c_uint32]:
        return (ctypes.c_uint32 * 3)(fourcc(selector), fourcc("glob"), 0)

    system = 1  # kAudioObjectSystemObject
    size = ctypes.c_uint32(0)
    devices_addr = address("dev#")
    ca.AudioObjectGetPropertyDataSize(system, devices_addr, 0, None, ctypes.byref(size))
    count = size.value // 4
    ids = (ctypes.c_uint32 * count)()
    ca.AudioObjectGetPropertyData(system, devices_addr, 0, None, ctypes.byref(size), ids)
    names: list[str] = []
    for dev in ids:
        ref = ctypes.c_void_p()
        sz = ctypes.c_uint32(8)
        ca.AudioObjectGetPropertyData(
            dev, address("lnam"), 0, None, ctypes.byref(sz), ctypes.byref(ref)
        )
        if not ref.value:
            continue
        buf = ctypes.create_string_buffer(256)
        cf.CFStringGetCString(ref.value, buf, 256, 0x08000100)
        cf.CFRelease(ref.value)
        names.append(buf.value.decode())
        if name.lower() in names[-1].lower():
            return int(dev)
    raise RuntimeError(f"audio.mic_device {name!r} not found; available devices: {names}")


def _select_device(engine: Any, name: str) -> None:
    device_id = _find_device_id(name)
    unit = engine.inputNode().audioUnit()
    toolbox = ctypes.CDLL(ctypes.util.find_library("AudioToolbox"))
    toolbox.AudioUnitSetProperty.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.c_void_p, ctypes.c_uint32,
    ]  # fmt: skip
    value = ctypes.c_uint32(device_id)
    unit_ptr = ctypes.c_void_p(unit.pointerAsInteger)
    status = toolbox.AudioUnitSetProperty(
        unit_ptr, _K_CURRENT_DEVICE, 0, 0, ctypes.byref(value), ctypes.sizeof(value)
    )
    if status != 0:
        raise RuntimeError(f"could not select mic device {name!r} (OSStatus {status})")


class MicSource:
    """`AudioSource` for the microphone; frames are tagged `mic`."""

    def __init__(
        self,
        enabled: bool = True,
        device: str | None = None,
        preflight: Callable[[], None] = require_microphone,
    ) -> None:
        self._enabled = enabled
        self._device = device or None
        self._preflight = preflight
        self._on_frames: Callable[[AudioFrames], None] | None = None
        self._engine: Any = None
        self._observer: Any = None
        self._running = False

    def start(self, on_frames: Callable[[AudioFrames], None]) -> None:
        if not self._enabled:
            return  # never touches the Microphone permission
        self._preflight()
        self._on_frames = on_frames
        self._running = True
        self._build()

    def stop(self) -> None:
        self._running = False
        self._teardown()

    def _build(self) -> None:
        engine = av.AVAudioEngine.alloc().init()
        if self._device:
            _select_device(engine, self._device)
        self._engine = engine
        self._observer = (
            NSNotificationCenter.defaultCenter().addObserverForName_object_queue_usingBlock_(
                av.AVAudioEngineConfigurationChangeNotification,
                engine,
                None,
                self._on_config_change,
            )
        )
        self._install_tap_and_start()

    def _install_tap_and_start(self) -> None:
        """(Re)install the input tap for the node's current format and start the engine."""
        engine = self._engine
        node = engine.inputNode()
        node.removeTapOnBus_(0)
        fmt = node.outputFormatForBus_(0)
        resampler = StreamResampler(fmt.sampleRate(), 1, "mic")

        def tap(buffer: Any, when: Any) -> None:
            callback = self._on_frames
            n = int(buffer.frameLength())
            data = buffer.floatChannelData()
            if callback is None or n == 0 or data is None:
                return
            channels = int(buffer.format().channelCount())
            planes = [
                np.frombuffer(data[c].as_buffer(n), dtype=np.float32) for c in range(channels)
            ]
            mono = planes[0] if channels == 1 else np.mean(planes, axis=0, dtype=np.float32)
            frames = resampler.process(mono)
            if frames is not None:
                callback(frames)

        node.installTapOnBus_bufferSize_format_block_(0, TAP_BUFFER, fmt, tap)
        ok, err = engine.startAndReturnError_(None)
        if not ok:
            raise RuntimeError(f"AVAudioEngine failed to start: {err}")

    def _on_config_change(self, _notification: Any) -> None:
        """Device or format changed: the engine has stopped; re-tap with the new format."""
        if not self._running or self._engine is None:
            return
        log.info("mic_config_changed")
        try:
            self._install_tap_and_start()
        except Exception as e:
            log.warning("mic_rebuild_failed", error=str(e))

    def _teardown(self) -> None:
        engine, self._engine = self._engine, None
        observer, self._observer = self._observer, None
        if observer is not None:
            NSNotificationCenter.defaultCenter().removeObserver_(observer)
        if engine is not None:
            engine.inputNode().removeTapOnBus_(0)
            engine.stop()
