# Spec Delta

## Purpose

Covers starting and stopping Cluelee, granting the macOS permissions it needs, diagnosing setup problems, and installing it as a standalone app.

## ADDED Requirements

### Requirement: Single command start
`cluelee run` (and launching `Cluelee.app`) SHALL validate config, check permissions, start audio capture, transcription, hotkeys and the hidden overlay, and keep running until quit. A second instance SHALL exit with a message that Cluelee is already running.

#### Scenario: Normal start
- **WHEN** all permissions are granted and the user runs `cluelee run`
- **THEN** within 5 s the overlay status shows `Listening · <model>` and brightness-up produces answers

### Requirement: Guided permission onboarding
On first launch, or when a needed permission is missing, the system SHALL explain why each of Microphone, Screen Recording and Accessibility is needed, request them one at a time, and open the matching System Settings pane. Permissions not needed by the current config (e.g. Microphone when `audio.mic_enabled = false`) SHALL not be requested.

#### Scenario: Fresh install
- **WHEN** Cluelee.app launches for the first time
- **THEN** the user is guided through each required permission and the app starts listening once all are granted

### Requirement: Doctor command
`cluelee doctor` SHALL print a pass/fail line for config validity, each required permission, the LLM (a 1-token test request), the transcription engine (model present or key set), and brightness-key reception, each with a fix hint, and exit non-zero if any required check fails.

#### Scenario: Missing key
- **WHEN** the configured model's API key is absent
- **THEN** doctor prints a failing LLM line with the env var name and exits non-zero

### Requirement: Transcription stops before teardown
On quit the app SHALL stop audio sources, then cancel and await the transcription consumer while the event loop is still running, so no speech-detection code runs during interpreter shutdown.

### Requirement: Clean quit
The system SHALL quit on SIGINT/SIGTERM, on a `quit` chord (`hotkeys.chords.quit`, default `cmd+shift+q`), or via `cluelee stop`, releasing the event tap, audio streams and overlay so the brightness keys behave normally again immediately.

#### Scenario: Quit restores brightness keys
- **WHEN** the user quits Cluelee and then presses brightness-up
- **THEN** the display brightness increases

### Requirement: Standalone app bundle
The project SHALL build a `Cluelee.app` bundle that runs without a terminal or a Python install, shows no Dock icon, and holds its own permission grants.

#### Scenario: Run from Applications
- **WHEN** the user copies Cluelee.app to /Applications and opens it
- **THEN** it runs with no Dock icon and permission prompts name "Cluelee", not the terminal

### Requirement: Optional launch at login
When `app.launch_at_login = true`, the system SHALL register itself to start at login, and SHALL unregister when set to false.

#### Scenario: Enable
- **WHEN** the user sets `app.launch_at_login = true` and restarts Cluelee
- **THEN** Cluelee appears in System Settings › General › Login Items and starts after the next login
