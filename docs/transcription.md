# Live transcription

`cluelee transcribe listen` prints a live transcript of both sides of a call:

```
[14:03:21] them: What is the time complexity of quicksort?
[14:03:27] me: On average n log n, worst case n squared.
```

`them` is system audio (Zoom, Meet, Teams, a video, ...), `me` is the microphone.

## Permissions

| What | Permission (System Settings > Privacy & Security) | Detected by |
|---|---|---|
| System audio (`them`) | Screen Recording (ScreenCaptureKit needs it even for audio-only) | `CGPreflightScreenCaptureAccess()` |
| Microphone (`me`) | Microphone | `AVCaptureDevice.authorizationStatusForMediaType_` |

Grant them to the app that launches Cluelee (Terminal, iTerm, ...), then quit and reopen it.
`uv run cluelee doctor` reports which one is missing. Without Screen Recording the mic keeps
working and a warning names the missing permission. With `audio.mic_enabled = false` the
Microphone permission is never requested.

## Engines

Set `transcription.engine` (and optionally `transcription.model`) in `config.toml`:

| Engine | Where | Setup |
|---|---|---|
| `mlx-whisper` (default) | local, Apple Silicon GPU | `uv run cluelee transcribe prefetch` downloads the model (default `mlx-community/whisper-base-mlx`; also `...-small-mlx`, `...-large-v3-turbo`) |
| `faster-whisper` | local, CPU | `uv sync --extra cpu-whisper`, then `prefetch` (model e.g. `base`, `small`) |
| `deepgram` | cloud | `export DEEPGRAM_API_KEY=...` (default model `nova-3`) |
| `openai` | cloud | `export OPENAI_API_KEY=...` (default model `gpt-4o-mini-transcribe`) |

Local engines work offline. Silence is never sent to cloud engines: a voice-activity detector
only passes closed speech segments (a segment ends after 600 ms of silence, or at 15 s).

`transcription.context_minutes` (default 10) is how much transcript is kept in memory. Nothing
is written to disk.

Answers do not use all of that: `answer.transcript_minutes` (default 5) is the window of
transcript sent to the model when you trigger an answer, and audio older than that is ignored.

## Seeing the transcript

- `cluelee run --echo` prints each finalised segment as `[HH:MM:SS] them: text` /
  `[HH:MM:SS] me: text` as it arrives.
- The overlay shows the last 3 transcript lines under the status line while no answer is
  displayed. Press `toggle_transcript` (⌘⇧T by default) to switch the overlay body between the
  current answer and the full rolling transcript (newest at the bottom; it follows new lines
  unless you scrolled up; `scroll_up`/`scroll_down` scroll it). `clear` empties it.

## Use headphones

If the microphone hears your speakers, the remote side shows up twice. Cluelee drops a `me`
segment that is at least 80% similar to a `them` segment from the last 5 seconds, but headphones
are the reliable fix.

## Commands

```sh
uv run cluelee transcribe prefetch   # download/check the configured engine
uv run cluelee transcribe listen     # Ctrl-C to stop
```

The line under each segment is how long after the (padded) end of speech it was printed.
