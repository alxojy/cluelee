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

## Under Orca: grant the terminal host, not Orca.app

Processes started from an Orca terminal are attributed to **Orca Terminal Host.app**, a helper that Orca.app's list doesn't show. Find it with:

```sh
ls -d ~/Library/Application\ Support/orca/daemon-host/macos/terminal-host-*/app.noindex/Orca\ Terminal\ Host.app
```

In the Privacy pane, click **+**, press ⌘⇧G and paste that path. The folder hash changes when Orca updates, so grant the new host again after an update. `cluelee doctor` must pass from an Orca terminal before any live run.

## Pitfalls seen on real hardware

- **A window ignores clicks** (for example, the setup window's button does nothing): the app ran `AppHelper.runConsoleEventLoop()`, which never dispatches NSApplication events. Use `AppHelper.runEventLoop(installInterrupt=True)` and keep a strong reference to window controllers.
- **The overlay opens on the wrong monitor**: `NSScreen.mainScreen()` is the screen with key focus, not the built-in one. The overlay picks a display through `overlay.display` (`builtin` by default). `cluelee overlay reset-position` clears a saved position that is stuck off-screen.
- **Synthetic keys**: `.claude/skills/live-answer-test/scripts/press.py up|down` posts a brightness press. Never post one while Cluelee isn't swallowing it, or the real brightness changes.
- **Real keys in tests**: an autouse fixture in `tests/conftest.py` strips `CLUELEE_*` and `*_API_KEY` env vars and hides the user's config, `secrets.ini` and Keychain from every test, live ones included. Run live LLM checks through the CLI instead (`cluelee llm test`, `cluelee doctor`, or the live-answer-test skill), because the CLI reads the real keys.
