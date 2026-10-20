# Tasks

## 1. Answer flow (headless)

- [x] 1.1 Implement `flow/prompt.py` and `flow/profiles/{general,interview,sales,meeting}.md` (profile, context file, instructions, transcript/screen/history sections); verify snapshot tests of the composed prompt for each profile, with image vs OCR screen context
- [x] 1.2 Implement `flow/session.py` (answer history capped at `history_turns`, clear) ; verify unit tests
- [x] 1.3 Implement `flow/answer.py` state machine (synchronous `Thinking…`, concurrent context gathering, cancel-on-retrigger, error → status line); verify unit tests with fakes for each answer-flow scenario, including a timing test that `Thinking…` is set before the first await
- [x] 1.4 Add `tests/e2e/test_answer_flow.py`: fake audio feeding fixture transcript segments → `FakeTrigger.fire("answer")` → `FakeLLM` → `FakeOverlay` receives status + streamed text; covers double press, clear, LLM error; verify it runs in `make verify`

## 2. App wiring and CLI

- [x] 2.1 Implement `app.py` composition root (threads per design.md) and `cluelee run [--echo]` (`--echo` mirrors status and streamed answers to stdout for debugging); verify a test that builds the app with fakes, starts it, fires answer, and shuts down cleanly
- [x] 2.2 Single-instance lock + socket, `cluelee stop`, quit chord, SIGINT/SIGTERM; verify tests for second-instance refusal and stop command
- [x] 2.3 Complete `cluelee doctor` (config, permissions, LLM 1-token test with TTFT, STT engine, brightness-key reception prompt); verify CLI tests with mocked checks and non-zero exit on failure

## 3. Onboarding and packaging

- [x] 3.1 Implement `onboarding.py` permission steps (only permissions required by config); verify unit tests for which steps are produced per config
- [ ] 3.2 Add `packaging/` py2app config, Info.plist (`LSUIElement`, usage strings, bundle id), `make app` producing `dist/Cluelee.app` ad-hoc signed; verify `make app` succeeds and `plutil -p dist/Cluelee.app/Contents/Info.plist` shows `LSUIElement => 1`
- [x] 3.3 Implement `app.launch_at_login` via SMAppService; verify unit test with SMAppService mocked
- [ ] 3.4 README: quickstart (install, `make app`, first run, permissions), usage (keys, profiles, context file), troubleshooting via `doctor`; verify quickstart commands run as written

## 4. E2E verification

- [ ] 4.1 `make verify` passes; paste tail into PR
- [ ] 4.2 Live, terminal mode (needs all three permissions and an LLM key; run `orca orchestration check` first): `uv run cluelee doctor` all green; `uv run cluelee run`, play `tests/fixtures/interview_question.wav` with `afplay`, press brightness-up; record time to `Thinking…` and to first token and paste the answer as echoed by `--echo` (normal screenshots exclude the overlay by design)
- [ ] 4.3 Live, app mode: `make app && open dist/Cluelee.app`; confirm onboarding names "Cluelee", no Dock icon, answer works, and a Zoom/QuickTime full-screen recording during an answer does not show the overlay; attach the recording frame
- [ ] 4.4 Repeat 4.2 with `CLUELEE_LLM__MODEL=deepseek/deepseek-chat` and `screen.mode=auto` to confirm OCR path and provider swap; paste output
- [ ] 4.5 Quit with ⌘⇧Q and confirm brightness-up changes brightness again
