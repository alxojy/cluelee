# Spec Delta

## Purpose

Lets the user fire assistant actions (answer, show/hide, clear, scroll) from any app with discreet key gestures — by default the MacBook brightness keys — without changing focus.

## ADDED Requirements

### Requirement: Brightness keys fire actions
The system SHALL detect presses of the built-in keyboard's brightness-up and brightness-down keys while any application is focused and fire the actions configured in `hotkeys.brightness_up` (default `answer`) and `hotkeys.brightness_down` (default `toggle_overlay`).

#### Scenario: Answer from a meeting
- **WHEN** Zoom is focused and the user presses brightness-up
- **THEN** an `answer` action fires and Zoom keeps keyboard focus

#### Scenario: Function-key mode
- **WHEN** "Use F1, F2, etc. keys as standard function keys" is enabled and the user presses F2
- **THEN** the action mapped to brightness-up fires

### Requirement: Intercepted keys are swallowed
When `hotkeys.swallow = true` (default), the system SHALL prevent mapped brightness presses from reaching macOS, so screen brightness and the brightness HUD do not change. When `false`, brightness SHALL change normally and the action still fires.

#### Scenario: Brightness unchanged
- **WHEN** swallow is on and the user presses brightness-up
- **THEN** the action fires and display brightness is unchanged with no brightness HUD shown

### Requirement: One action per physical press
The system SHALL fire on key-down only, ignore auto-repeat while the key is held, and ignore presses within `hotkeys.debounce_ms` (default 250) of the previous press of the same key.

#### Scenario: Held key
- **WHEN** the user holds brightness-up for 2 s
- **THEN** exactly one `answer` action fires

### Requirement: Configurable fallback chords
The system SHALL also fire actions from the chords in `hotkeys.chords` (defaults: `cmd+enter` answer, `cmd+backslash` toggle_overlay, `cmd+shift+t` toggle_transcript, `cmd+shift+k` clear, `cmd+up` scroll_up, `cmd+down` scroll_down, `cmd+shift+q` quit) and SHALL swallow a matched chord so the focused app does not receive it. A chord set to `""` is disabled.

#### Scenario: External keyboard without brightness keys
- **WHEN** the user presses ⌘↩ on an external keyboard
- **THEN** an `answer` action fires and the focused app does not receive ⌘↩

### Requirement: Permission and tap health
The system SHALL detect a missing Accessibility permission at startup and report it with the System Settings path. If macOS disables the event tap at runtime (timeout or user input), the system SHALL re-enable it within 1 second.

#### Scenario: Tap disabled by timeout
- **WHEN** macOS disables the tap because a callback was slow
- **THEN** the tap is re-enabled and the next brightness press fires its action

### Requirement: Trigger test command
`cluelee trigger test` SHALL print each detected action with the key that fired it until interrupted, so the user can confirm their keyboard works.

#### Scenario: Confirming keys
- **WHEN** the user runs `cluelee trigger test` and presses brightness-down
- **THEN** a line `toggle_overlay  (brightness_down)` is printed
