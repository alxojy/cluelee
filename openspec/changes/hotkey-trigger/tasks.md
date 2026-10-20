# Tasks

## 1. Classification (headless)

- [ ] 1.1 Implement `trigger/keymap.py` classifying system-defined brightness events (key state, repeat flag) and F1/F2 keyDowns into `(key_name, action)` per config; verify unit tests using recorded `data1` values for down, up, repeat, and unrelated media keys (volume) passing through untouched
- [ ] 1.2 Implement debounce and auto-repeat suppression; verify a test that a 2 s held-key sequence yields exactly one action
- [ ] 1.3 Implement `trigger/chords.py` parsing and matching (`""` disables, invalid chord raises config error naming it); verify unit tests for each default chord and invalid inputs

## 2. Event tap

- [ ] 2.1 Implement `trigger/event_tap.py` `TriggerSource` (session tap on main run loop, swallow per `hotkeys.swallow`, re-enable on disabled-by-timeout/user-input); verify with a unit test feeding synthetic events into the callback with PyObjC objects mocked
- [ ] 2.2 Accessibility preflight with spec error message, registered in `trigger/doctor.py`; verify unit test with the AX check mocked
- [ ] 2.3 Implement `trigger/cli.py` with `cluelee trigger test`; verify CLI test with `FakeTrigger`
- [ ] 2.4 Write `docs/hotkeys.md` (defaults table, function-key mode, `swallow`, chords, Accessibility grant); verify the config snippet parses in a test

## 3. E2E verification

- [ ] 3.1 `make verify` passes; paste tail into PR
- [ ] 3.2 Live (needs Accessibility for the terminal): run `uv run cluelee trigger test`, press brightness-up, brightness-down, hold brightness-up for 2 s, press ⌘↩; paste output and state whether display brightness changed (it must not). If brightness keys are not received, record that and the IOHID investigation result per design.md Risks, and raise an escalation to the coordinator
