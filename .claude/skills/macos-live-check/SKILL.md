---
name: macos-live-check
description: Run Cluelee's live checks (real mic, screen capture, event taps, overlay, LLM) on a real Mac and grant the needed macOS permissions.
---

# macOS live checks

Live tests are marked `@pytest.mark.live` and are skipped unless `CLUELEE_LIVE=1`:

```sh
CLUELEE_LIVE=1 uv run pytest -m live
```

All workers share one physical Mac. Ask the coordinator before running a live check that grabs global state (event taps, overlay, audio playback, screen recording). Never fake a result: if a permission or API key is missing, say so in the PR.

## Permissions per check

| Check | Permission (System Settings > Privacy & Security) |
|---|---|
| Microphone capture | Microphone |
| System audio / screenshots (ScreenCaptureKit) | Screen Recording |
| Brightness-key / global hotkey event tap | Accessibility (and Input Monitoring) |
| Overlay window | none |
| LLM live runs | provider API key (env var or `cluelee secrets set <provider>`); use the cheapest model, a handful of requests |

## Granting a permission

Grant it to the app that launches the test (Terminal, iTerm, Orca): open System Settings > Privacy & Security > the category above, enable the toggle for that app, then fully quit and relaunch it. Absence shows up as a failing `cluelee doctor` check or a permission error from the test.
