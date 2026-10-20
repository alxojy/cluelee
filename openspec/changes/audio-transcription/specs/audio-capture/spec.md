# Spec Delta

## Purpose

Captures what the other call participants say (system audio) and what the user says (microphone) as a continuous, normalised audio stream for transcription.

## ADDED Requirements

### Requirement: System audio capture without extra drivers
The system SHALL capture audio played by other applications (e.g. Zoom, Google Meet in a browser, Teams) without requiring the user to install a virtual audio device, and SHALL exclude Cluelee's own audio.

#### Scenario: Remote speaker on a call
- **WHEN** a meeting app plays a remote participant's voice
- **THEN** frames tagged `system` containing that audio are delivered

### Requirement: Microphone capture
The system SHALL capture the default input device, or the device named in `audio.mic_device`, as frames tagged `mic`. Setting `audio.mic_enabled = false` SHALL disable it.

#### Scenario: Mic disabled
- **WHEN** `audio.mic_enabled = false`
- **THEN** no `mic` frames are produced and the Microphone permission is never requested

### Requirement: Normalised frame format
The system SHALL deliver all audio as 16 kHz mono float32 frames with a monotonic timestamp and channel tag, regardless of the source device's native format.

#### Scenario: 48 kHz stereo device
- **WHEN** the device delivers 48 kHz stereo audio
- **THEN** delivered frames are 16 kHz mono with timestamps that increase without gaps

### Requirement: Permission-aware startup
The system SHALL detect missing Screen Recording or Microphone permission before capture starts and report which permission is missing and where to grant it, instead of silently capturing nothing.

#### Scenario: Screen Recording not granted
- **WHEN** capture starts without Screen Recording permission
- **THEN** an error names "Screen Recording", the System Settings path, and that system audio is unavailable; mic capture continues if permitted

### Requirement: Device change resilience
The system SHALL keep capturing when the default input or output device changes (e.g. AirPods connect), resuming within 2 seconds.

#### Scenario: AirPods connect mid-call
- **WHEN** the default output switches to AirPods during capture
- **THEN** system audio frames resume within 2 s without restarting the app
