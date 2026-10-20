# Spec Delta

## Purpose

Shows answers to the user in an overlay that the other side of a call cannot see in screen shares, recordings or screenshots, and that never takes focus from the user's meeting app.

## ADDED Requirements

### Requirement: Invisible to screen capture
The overlay SHALL not appear in screen captures taken by other processes, including full-display shares in Zoom, Google Meet (Chrome), Microsoft Teams, QuickTime screen recording, and `screencapture` screenshots, while remaining visible on the physical display.

#### Scenario: Sharing entire screen in Zoom
- **WHEN** the user shares their whole display in Zoom and an answer is shown
- **THEN** the remote participant's view shows the content beneath the overlay, not the overlay

#### Scenario: Screenshot
- **WHEN** `screencapture -x out.png` runs while the overlay is visible
- **THEN** `out.png` contains no overlay pixels

### Requirement: Never steals focus
Showing, updating or hiding the overlay SHALL not activate Cluelee or change the key window. Keystrokes SHALL continue to go to the previously focused app.

#### Scenario: Typing in a meeting chat while an answer streams
- **WHEN** an answer streams while the user types in Zoom chat
- **THEN** all keystrokes land in Zoom chat

### Requirement: Hidden from Dock, app switcher and Mission Control
While running, Cluelee SHALL show no Dock icon, SHALL not appear in the ⌘⇥ switcher, and the overlay SHALL not appear as a window in Mission Control.

#### Scenario: App switcher
- **WHEN** the user presses ⌘⇥ while Cluelee runs
- **THEN** Cluelee is not listed

### Requirement: Always on top across Spaces and full screen
The overlay SHALL float above normal windows on every Space, including over full-screen apps.

#### Scenario: Full-screen meeting
- **WHEN** the meeting app is full screen on its own Space and an answer arrives
- **THEN** the overlay is visible above it

### Requirement: Streaming Markdown display
The overlay SHALL render answer text incrementally as Markdown (headings, lists, bold, inline code, fenced code blocks with syntax highlighting) and SHALL auto-scroll to follow new text unless the user has scrolled up.

#### Scenario: Code answer
- **WHEN** an answer containing a fenced Python block streams in
- **THEN** the block renders monospaced and highlighted while text is still arriving

### Requirement: Status line
The overlay SHALL display a status line showing the current state (`Listening`, `Thinking…`, `Answering`, or an error message) and the active model name.

#### Scenario: Error shown
- **WHEN** an answer fails with an auth error
- **THEN** the status line shows the error's one-line message and the overlay stays visible

### Requirement: Show, hide and scroll via actions
The overlay SHALL respond to `toggle_overlay`, `scroll_up` and `scroll_down` actions, and hiding SHALL remove it from the display immediately without discarding the current answer.

#### Scenario: Toggle
- **WHEN** the overlay is visible and `toggle_overlay` fires twice
- **THEN** it hides, then reappears showing the same answer

### Requirement: Live transcript view
While no answer is shown the overlay SHALL display the last 3 transcript lines under the status line, updating as segments arrive. A `toggle_transcript` action SHALL switch the overlay body between the current answer and the full rolling transcript (scrollable, newest at the bottom, following new lines unless the user scrolled up). Transcript text SHALL be HTML-escaped.

#### Scenario: Toggle transcript
- **WHEN** an answer is shown and `toggle_transcript` fires
- **THEN** the full transcript is shown, and firing it again shows the answer again

### Requirement: Position, size and appearance are configurable
The overlay SHALL be draggable by its status line without taking focus, SHALL place itself on the display chosen by `overlay.display` (`builtin` default, `main`, or `pointer`) at that display's top-right, SHALL restore its last position (stored with its display in `~/Library/Application Support/Cluelee/overlay.json`) on launch only if that display is connected and the position overlaps it, and SHALL honour `overlay.opacity`, `overlay.width`, `overlay.max_height` and `overlay.click_through`.

#### Scenario: Monitor disconnected
- **WHEN** the saved position was on an external monitor that is no longer connected
- **THEN** the overlay opens fully on the display chosen by `overlay.display`

#### Scenario: Built-in display with an external monitor
- **WHEN** `overlay.display = "builtin"`, an external monitor is also connected, and there is no saved position
- **THEN** the overlay opens at the top-right of the built-in display

#### Scenario: Drag
- **WHEN** the user drags the status line
- **THEN** the panel moves and its position and display are saved, and focus does not change

#### Scenario: Reset position
- **WHEN** the user runs `cluelee overlay reset-position`
- **THEN** the saved position is deleted and the command prints where the overlay will appear next launch

#### Scenario: Click-through
- **WHEN** `overlay.click_through = true`
- **THEN** clicks on the overlay go to the window beneath it
