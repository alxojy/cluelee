# Design

## Context

Implements the `AudioSource` and `Transcriber` ports from `project-scaffold`. Permissions: **Screen Recording** (ScreenCaptureKit, even for audio-only) and **Microphone**. Detection: `CGPreflightScreenCaptureAccess()` and `AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeAudio)`.

## Goals / Non-Goals

**Goals:** both sides of a call; local-first transcription; latency low enough that the question is in the transcript when the user presses the key.

**Non-Goals:** diarisation of multiple remote speakers (all remote voices are `them`); translation; saving recordings.

## Decisions

### System audio: ScreenCaptureKit audio-only stream
`SCStream` with `SCStreamConfiguration.capturesAudio = True`, `excludesCurrentProcessAudio = True`, a minimal 2×2 video size at 1 fps (video output is required but discarded), `sampleRate = 48000`, `channelCount = 1`. Audio `CMSampleBuffer`s are converted to numpy via `CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer`. Alternatives: BlackHole/Loopback virtual device (requires user to install a driver and reroute output — rejected); Core Audio process taps (`AudioHardwareCreateProcessTap`, macOS 14.2+) — viable fallback, more PyObjC plumbing, kept as plan B if SCK audio proves unreliable. If PyObjC SCK callbacks prove unworkable, fall back to a ~100-line Swift helper that writes PCM to stdout; must be justified in the PR.

### Microphone: AVAudioEngine input tap
`AVAudioEngine.inputNode.installTapOnBus_...`; listens for `AVAudioEngineConfigurationChangeNotification` to rebuild on device change. Alternative: `sounddevice` (PortAudio) — simpler but does not survive device switches well.

### Resampling and VAD
`soxr` to 16 kHz mono. Silero VAD (ONNX, ~2 MB) per channel; a segment closes after 600 ms of silence or at 15 s. Cloud streaming engines (Deepgram) receive only VAD-positive audio plus 300 ms padding.

### Engines
- `mlx-whisper` default (`mlx-community/whisper-base-mlx`; `small`/`large-v3-turbo` configurable). Fast on Apple Silicon GPU.
- `faster-whisper` optional extra (`uv sync --extra cpu-whisper`).
- `deepgram` via websocket streaming, `interim_results=false`, `smart_format=true`.
- `openai` posts closed VAD segments to the transcription endpoint (`transcription.model`, default `gpt-4o-mini-transcribe`).
Engines register by name in a dict; config validation lists the keys.

### Threading
Capture callbacks run on OS audio threads: they only resample and enqueue. A transcription worker on the asyncio thread pulls segments, runs the engine (local engines in a thread executor), and appends to `TranscriptBuffer` (lock-protected). `TranscriptBuffer.snapshot()` returns an immutable list for the answer flow.

## Risks / Trade-offs

- [SCK audio requires Screen Recording permission, which looks alarming to users] → `doctor` and onboarding explain why; mic-only mode still works.
- [Echo: mic picks up speaker output, duplicating `them` text as `me`] → recommend headphones in `docs/transcription.md`; drop `me` segments whose text is ≥80% similar to a `them` segment within the last 5 s.
- [Whisper hallucinations on noise ("Thank you for watching")] → VAD gating plus a small blocklist of known hallucination phrases on short segments.
- [Model download on first run is slow] → `cluelee transcribe prefetch` downloads the configured model.
