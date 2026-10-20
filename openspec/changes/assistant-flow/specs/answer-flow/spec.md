# Spec Delta

## Purpose

Defines how a trigger becomes an answer on screen: which context is gathered, how the prompt is composed, how answers stream, and how follow-ups and interruptions behave.

## ADDED Requirements

### Requirement: Answer on trigger
When an `answer` action fires, the system SHALL gather the transcript from the last `answer.transcript_minutes` minutes (default 5) and screen context per `screen.mode`, send them to the configured model, and stream the reply into the overlay, showing the overlay if hidden.

#### Scenario: Interview question
- **WHEN** the remote speaker says "How would you reverse a linked list?" and the user presses brightness-up
- **THEN** the overlay appears and streams an answer to that question

### Requirement: Transcript visibility
`cluelee run --echo` SHALL print each finalised transcript segment as `[HH:MM:SS] them: text` or `[HH:MM:SS] me: text` as it arrives, and the overlay SHALL show the live transcript (see stealth-overlay). Audio older than `answer.transcript_minutes` SHALL be ignored when answering.

### Requirement: Responsive feedback
The overlay SHALL show `Thinking…` within 150 ms of the trigger, and the first answer text SHALL appear as soon as the model emits it.

#### Scenario: Immediate feedback
- **WHEN** the user presses the answer key
- **THEN** the status line reads `Thinking…` within 150 ms, before any network response

### Requirement: Answer the latest question
The prompt SHALL instruct the model to identify the most recent question or request addressed to the user (`me`) in the transcript and answer it directly and concisely, using screen context when relevant. With no identifiable question, it SHALL summarise the last exchange and suggest what the user could say next.

#### Scenario: No question asked
- **WHEN** the transcript contains only small talk and the user triggers an answer
- **THEN** the overlay shows a short summary and a suggested reply

### Requirement: Profiles and user context
The system SHALL compose the system prompt from the profile named in `answer.profile` (`general` default, `interview`, `sales`, `meeting`, or a path to a custom Markdown file), plus the contents of `answer.context_file` (e.g. a résumé) and `answer.instructions` if set.

#### Scenario: Interview profile with résumé
- **WHEN** `answer.profile = "interview"` and `answer.context_file` points to a résumé
- **THEN** answers to "tell me about yourself" draw on the résumé in first person

### Requirement: Follow-ups use session history
Within a session, the prompt SHALL include the previous answers (up to `answer.history_turns`, default 3) so a repeat trigger can continue or refine the last answer.

#### Scenario: Follow-up
- **WHEN** the interviewer asks "and what's its space complexity?" after a previous answer about reversing a linked list
- **THEN** the new answer refers to the linked-list solution

### Requirement: New trigger interrupts the current answer
An `answer` trigger while an answer is streaming SHALL cancel the in-flight answer and start a new one with fresh context.

#### Scenario: Double press
- **WHEN** the user presses brightness-up twice, two seconds apart
- **THEN** the first answer stops, and only the second streams in the overlay

### Requirement: Clear resets the session
A `clear` action SHALL empty the transcript, the answer history and the overlay.

#### Scenario: New call
- **WHEN** the user fires `clear` between two meetings
- **THEN** the next answer contains no context from the previous meeting

### Requirement: Failures are visible and non-fatal
Any LLM, transcription or capture failure during an answer SHALL be shown on the overlay status line, SHALL not crash the app, and the next trigger SHALL work normally.

#### Scenario: Network drop
- **WHEN** the network is down and the user triggers an answer
- **THEN** the status line shows a `network` error and the app keeps listening
