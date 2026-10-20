---
name: live-answer-test
description: Run Cluelee end to end on this Mac with no one at the keyboard - play a spoken interview question, press brightness-up synthetically, and read the transcript and streamed answer from `cluelee run --echo`. Use after changes to transcription, the answer flow, prompts or the LLM path, or when the user asks to "test it live".
---

# Live answer test

Exercises the real path: system audio → transcription → brightness-up → screen context → LLM → overlay. It grabs global state (audio, the event tap, the overlay), so follow the live-check rules in `CLAUDE.md` and [macos-live-check](../macos-live-check/SKILL.md): one live run at a time on this Mac, and a handful of LLM requests at most.

## Before you start

- `uv run cluelee doctor` is all `ok` (Accessibility, Screen Recording, Microphone, LLM, speech engine). Under Orca the permissions belong to **Orca Terminal Host.app**, not Orca.app (see macos-live-check).
- No other Cluelee is running (`pgrep -fl "cluelee run"`). In a worktree without `secrets.ini`, export `CLUELEE_SECRETS_FILE=<worktree with secrets.ini>/secrets.ini`.
- Use a fast model. On this Mac, Groq gives the first token in about 1 to 1.5 s; Gemini takes 5 to 8 s and returns 503 when overloaded (notes in `docs/llm.md`).

## Steps

1. **Question clip.** `tests/fixtures/interview_question.wav` asks "how would you reverse a linked list?". For a different question (prefer something conversational, e.g. "what's the difference between a queue and a stack?"), write it to the scratchpad, not the repo:
   ```sh
   .claude/skills/live-answer-test/scripts/make_clip.sh "$SCRATCH/q.wav" "So, in your own words, what's the difference between a queue and a stack?"
   ```
   It prints what Whisper hears. Rephrase until that line matches.
2. **Start Cluelee** in the background and keep its output: `uv run cluelee run --echo 2>&1` (Bash `run_in_background`). Wait for the `Listening` status line.
3. **Play the clip**: `afplay -v 0.6 <clip>`. Within about 3 s, `--echo` prints `[HH:MM:SS] them: <question>`. A `me:` line appears only if someone speaks into the mic.
4. **Press brightness-up** within `answer.transcript_minutes` (default 5) of playing the clip. Older audio is ignored, and you get an answer to the wrong question:
   ```sh
   uv run python .claude/skills/live-answer-test/scripts/press.py up
   ```
   It refuses to run when `cluelee run` isn't running, because then the real brightness would change. If the user is at the Mac, they can press the physical key instead. That also checks that the screen brightness stays the same.
5. **Read the output**: `Thinking…`, then the answer streams in. Record the time from the press to the first token. A second press is a follow-up and should build on the previous answer.
6. **Stop**: `uv run cluelee stop`, then confirm with `pgrep -fl "cluelee run"`. Check the output for `Traceback`.

## What to report

A table with: transcript correct (and how long after the clip), time to first token, whether the answer addresses the question, follow-up behaviour, and any traceback. Report it as it happened. The overlay does not appear in screenshots, so `--echo` output is the evidence. Placement, dragging and the brightness HUD need the user's eyes; ask them.

## Known issues

- At quit, silero VAD may print a `TypeError … unsqueeze` traceback from `transcription.stopped`, plus a "leaked semaphore" warning. This is a known open bug. It does not affect answers, but report it.
- `rate_limit` from Groq: wait a minute. Groq models with an image attached can hit the first-token timeout, which is why `screen.prefer_text_for = ["groq"]` sends them OCR text instead.
