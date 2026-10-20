# Proposal

## Why

The feature changes each deliver one part (audio → transcript, keys → actions, screen, LLM, overlay). This change wires them into the product: press brightness-up during a call and, within a second or two, an answer to the question just asked starts streaming into the hidden overlay. It also makes the app installable and walks the user through the macOS permissions.

## What Changes

- The answer flow: on `answer`, snapshot the recent transcript, capture screen context, build the prompt, cancel any in-flight answer, and stream the reply into the overlay. Follow-up presses carry the session's previous Q&A.
- Prompt profiles (`general`, `interview`, `sales`, `meeting`) plus a user-supplied context file (e.g. résumé, product notes) and custom instructions.
- `clear` action resets transcript and answer history.
- `cluelee run` starts everything; `cluelee doctor` reports every permission, model and engine check; first-run onboarding requests permissions in order.
- A `Cluelee.app` bundle (accessory app, `LSUIElement`) so permissions are granted to Cluelee rather than the terminal, plus a login-item option.

## Capabilities

### New Capabilities
- `answer-flow`: what happens from a trigger to an answer on screen, including prompt composition and session memory.
- `app-lifecycle`: starting, onboarding/permissions, diagnosing and packaging the app.

### Modified Capabilities

## Impact

- New: `src/cluelee/app.py`, `src/cluelee/flow/` (`answer.py`, `prompt.py`, `profiles/*.md`, `session.py`), `src/cluelee/onboarding.py`, `packaging/` (py2app setup, Info.plist, icon), `tests/flow/`, `tests/e2e/`.
- Edits `cli.py` (`run`, `doctor` implementations) and README.
- Depends on all other changes: `project-scaffold`, `llm-providers`, `audio-transcription`, `hotkey-trigger`, `stealth-overlay`, `screen-context`.
