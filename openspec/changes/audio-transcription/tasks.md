# Tasks

## 1. Audio capture

- [ ] 1.1 Implement `audio/resample.py` (any rate/channels → 16 kHz mono float32); verify unit tests with 48 kHz stereo and 44.1 kHz mono synthetic sine input
- [ ] 1.2 Implement `audio/system_audio.py` (ScreenCaptureKit audio-only stream, own-process audio excluded) as an `AudioSource`; verify a `live` test that plays `tests/fixtures/speech.wav` via `afplay` and receives non-silent `system` frames
- [ ] 1.3 Implement `audio/mic.py` (AVAudioEngine tap, `mic_device`, `mic_enabled`, rebuild on configuration change); verify unit test for disabled mode and a `live` test receiving frames
- [ ] 1.4 Implement permission preflight for Screen Recording and Microphone with the error messages from the spec, and register both checks in `audio/doctor.py`; verify unit tests with the preflight functions mocked

## 2. Transcription pipeline

- [ ] 2.1 Implement `transcribe/vad.py` segmenter (600 ms silence close, 15 s max, per channel); verify tests using fixture WAVs (speech, silence, speech-with-pause)
- [ ] 2.2 Implement `transcribe/buffer.py` rolling `TranscriptBuffer` (labels, window expiry, clear, snapshot); verify unit tests for each live-transcription scenario on window and clear
- [ ] 2.3 Implement engine registry and `mlx-whisper` engine; verify a test transcribing `tests/fixtures/speech.wav` contains the expected key phrase (marked `live` if model download is needed)
- [ ] 2.4 Implement `faster-whisper` (optional extra), `deepgram` and `openai` engines; verify unit tests with mocked clients and a test that silence never reaches cloud clients
- [ ] 2.5 Implement echo de-duplication and hallucination blocklist; verify unit tests

## 3. CLI and docs

- [ ] 3.1 Implement `transcribe/cli.py` with `cluelee transcribe listen` and `cluelee transcribe prefetch`; verify a CLI test with `FakeAudioSource` + `FakeTranscriber`
- [ ] 3.2 Write `docs/transcription.md` (setup per engine, headphones recommendation, permissions); verify commands as written

## 4. E2E verification

- [ ] 4.1 `make verify` passes; paste tail into PR
- [ ] 4.2 Live (needs Screen Recording + Microphone for the terminal; see `.claude/skills/macos-live-check`): `CLUELEE_LIVE=1 uv run pytest -m live tests/audio tests/transcribe`, then run `uv run cluelee transcribe listen` while `afplay tests/fixtures/speech.wav` plays and while speaking into the mic; paste output showing both `them:` and `me:` lines and the observed pause-to-segment latency
