# Spec Delta

## Purpose

Turns captured audio into a speaker-labelled, rolling transcript using a speech-to-text engine the user chooses, so the latest question is available the moment the user asks for an answer.

## ADDED Requirements

### Requirement: Pluggable transcription engine
The system SHALL transcribe with the engine named by `transcription.engine`: `mlx-whisper` (default), `faster-whisper`, `deepgram` or `openai`, with the engine's model chosen by `transcription.model`. Adding an engine SHALL not require changes outside the transcription module.

#### Scenario: Switch to cloud engine
- **WHEN** `transcription.engine = "deepgram"` and `DEEPGRAM_API_KEY` is set
- **THEN** transcripts come from Deepgram and no local model is loaded

#### Scenario: Local engine works offline
- **WHEN** `transcription.engine = "mlx-whisper"` and the network is down
- **THEN** transcription continues normally

### Requirement: Low-latency segments
The system SHALL emit a finalised transcript segment no later than 3 seconds after the speaker stops talking (local engine on Apple Silicon, `base`-size model), and SHALL split continuous speech into segments of at most 15 seconds.

#### Scenario: Short question
- **WHEN** the remote speaker says "What is the time complexity of quicksort?" and pauses
- **THEN** a segment containing that text appears within 3 s of the pause

### Requirement: Speaker labelling by channel
Each segment SHALL be labelled `them` when it came from system audio and `me` when it came from the microphone.

#### Scenario: Interleaved conversation
- **WHEN** the remote speaker asks a question and the user replies
- **THEN** the transcript shows the question labelled `them` followed by the reply labelled `me`

### Requirement: Rolling transcript window
The system SHALL retain only segments from the last `transcription.context_minutes` minutes (default 10) in memory and SHALL support clearing the transcript on demand.

#### Scenario: Old segments expire
- **WHEN** a segment is older than the configured window
- **THEN** it is no longer included in the transcript snapshot

#### Scenario: Clear
- **WHEN** a clear is requested
- **THEN** the next snapshot contains no segments from before the clear

### Requirement: Silence is not transcribed
The system SHALL skip silence and non-speech audio so that it neither produces segments nor sends audio to cloud engines.

#### Scenario: Silent call
- **WHEN** 60 s of silence is captured
- **THEN** no segments are produced and no audio is sent to a cloud engine

### Requirement: Live transcript CLI
`cluelee transcribe listen` SHALL print segments as `[HH:MM:SS] them: text` until interrupted.

#### Scenario: Listening to a video
- **WHEN** the user runs `cluelee transcribe listen` while a video plays speech
- **THEN** labelled lines for that speech appear in the terminal
