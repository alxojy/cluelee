# Spec Delta

## Purpose

Captures what the user is looking at when they ask for an answer — as an image for vision models and as extracted text for text-only models — without including Cluelee's own overlay.

## ADDED Requirements

### Requirement: On-demand capture of the active display
The system SHALL capture, on request, the display that currently contains the mouse pointer, completing within 300 ms, and SHALL never capture continuously in the background.

#### Scenario: Two monitors
- **WHEN** the pointer is on the external monitor and a capture is requested
- **THEN** the image is of the external monitor

### Requirement: Own overlay excluded
Captured images SHALL never include Cluelee's overlay, even when it is visible over the captured region.

#### Scenario: Overlay over code
- **WHEN** the overlay is showing a previous answer over an editor and a capture is requested
- **THEN** the image shows the editor content beneath the overlay

### Requirement: Bounded image size
Captured images SHALL be scaled so the long edge is at most `screen.max_edge_px` (default 1568) while preserving aspect ratio.

#### Scenario: Retina 5K display
- **WHEN** a 5120×2880 display is captured
- **THEN** the image is 1568×882

### Requirement: On-device text extraction
The system SHALL extract visible text from a capture on-device, preserving reading order and line breaks, without sending the image anywhere.

#### Scenario: Code on screen
- **WHEN** a capture shows a Python function in an editor
- **THEN** the extracted text contains the function's lines in order

### Requirement: Screen context mode
The system SHALL provide screen context according to `screen.mode`: `off` (none), `image`, `ocr` (text only), or `auto` (image if the configured model accepts images and its provider is not listed in `screen.prefer_text_for` (default `["groq"]`), otherwise text).

#### Scenario: Off
- **WHEN** `screen.mode = "off"`
- **THEN** no capture is taken and Screen Recording permission is not required for this feature

### Requirement: Graceful degradation without permission
If Screen Recording permission is missing, a capture request SHALL return no screen context, report the missing permission once per session, and not block answering.

#### Scenario: Permission missing
- **WHEN** a capture is requested without Screen Recording permission
- **THEN** the answer proceeds with transcript only and the status reports "screen context unavailable: grant Screen Recording"
