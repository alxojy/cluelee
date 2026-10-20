# Proposal

## Why

To answer what was just asked on a call, Cluelee needs a live transcript of both sides: the other participants (system audio from Zoom/Meet/Teams) and the user (microphone). Like the LLM, the speech-to-text engine must be pluggable — local for privacy and zero cost, or cloud for accuracy.

## What Changes

- Capture system output audio via ScreenCaptureKit (no virtual audio driver such as BlackHole needed) and microphone audio via AVFoundation, each tagged with its channel.
- Pluggable `Transcriber` engines: `mlx-whisper` (default, local, Apple Silicon), `faster-whisper` (local, CPU), `deepgram` (cloud streaming), `openai` (cloud, chunked).
- Voice-activity-based chunking so local engines produce segments within a few seconds of speech ending.
- A rolling transcript buffer labelling each segment `them` (system) or `me` (mic), keeping the last `transcription.context_minutes` minutes.
- `cluelee transcribe listen` CLI command that prints the live transcript.

## Capabilities

### New Capabilities
- `audio-capture`: capturing system and microphone audio as normalised frames, with permission handling.
- `live-transcription`: turning captured audio into a labelled, rolling transcript with a pluggable engine.

### Modified Capabilities

## Impact

- New: `src/cluelee/audio/` (`system_audio.py`, `mic.py`, `resample.py`), `src/cluelee/transcribe/` (`vad.py`, `buffer.py`, `engines/{mlx,faster,deepgram,openai}.py`, `cli.py`), `tests/audio/`, `tests/transcribe/`, audio fixtures, `docs/transcription.md`. Dependencies are pre-installed by `project-scaffold`.
- Requires macOS Screen Recording (system audio) and Microphone permissions.
- Depends on `project-scaffold`.
