# CLAUDE.md

Cluelee: a Python (uv + PyObjC) macOS clone of Cluely. Specs live in `openspec/`; project constraints are in `openspec/config.yaml` (`context:`), so read that before planning or implementing. Build gate: `make verify`.

## Change order

1. `project-scaffold` alone (freezes `src/cluelee/core/ports.py`, config, `make verify`).
2. In parallel: `llm-providers`, `audio-transcription`, `hotkey-trigger`, `stealth-overlay`, `screen-context`.
3. `assistant-flow` last (depends on all of the above).

Feature workers never edit `src/cluelee/core/`; a port that needs changing goes to the coordinator as a `question` and ships as its own small change first.

## Multi-agent implementation

When implementing more than one OpenSpec change, split the work across Orca orchestration workers without being asked, so each worker gets its own tab in Orca. This session is the coordinator.

- Before coordinating, run `orca skills get orchestration --full` and follow it; command flags change between Orca versions.
- Create one Run for the batch (`orca orchestration run-create`), one Task per change (`task-create`, with dependencies between changes expressed as task dependencies), and start one worker per ready task:  
`orca orchestration worker-start --task <taskId> --worktree new-child --name <change-name> --agent claude --model sonnet --setup run --json`
- The task spec tells the worker to run `/opsx:apply <change-name>`, commit on its own branch, and edit only its own change's files: the files listed in that change's `tasks.md` and its `openspec/changes/<name>/` folder. It never edits `openspec/specs/` or another change's folder.
- Shared foundation work (shared types, DB schema, config, scaffolding) runs first on its own and merges before parallel work starts. Changes that depend on other changes wait until those are merged.
- Wait for results with `orca orchestration check --wait --types worker_done,escalation,question`, answer questions, and release finished workers with `worker-release`.
- Before `worker_done`, the worker runs `make verify` (ruff, mypy --strict, unit tests, headless e2e) plus any live checks in its change's "E2E verification" task group, pushes its branch to `origin`, and opens a PR against `main` with `gh pr create`. The PR body summarizes the change and includes the verify output tail and any smoke/CLI output or screenshots the tasks ask for. The worker reports the PR URL in `worker_done`.
- The coordinator merges PRs one at a time with `gh pr merge --squash --delete-branch`, and only after CI on the PR is green (`gh pr checks <n> --watch`). The user reviews PRs on GitHub, possibly after merge, and their review comments become follow-up PRs. After each merge the coordinator pulls `main` and runs `make verify`. It resolves conflicts or sends them back to the owning worker (`orca orchestration send --to dispatch:<id>`), then syncs/archives each change in a separate PR.
- Pull `main` before starting a wave, so new worktrees branch from the latest merged state.
- If changes overlap heavily on the same core files, implement them one after another in this session instead.
- If the Orca runtime isn't reachable (`orca status --json` fails), fall back to the Agent tool with `isolation: "worktree"`, one subagent per change, under the same rules.

## Live checks (real Mac hardware)

- Live checks need macOS permissions (Microphone, Screen Recording, Accessibility) granted to the terminal or Orca; how to run them is in `.claude/skills/macos-live-check` (added by `project-scaffold`). Never fake a live check: if a permission or API key is missing, say so in the PR.
- All workers share one physical Mac. Live checks that grab global state (event taps on the brightness keys, the overlay, audio playback via `afplay`, screen recordings) collide when run at once, so a worker asks the coordinator (`question`) before starting one and the coordinator grants them one at a time.
- Coordinator messages sent with `orca orchestration send` don't interrupt a running worker. Workers must run `orca orchestration check` before any live run (LLM calls with real keys, hardware checks), not only before `worker_done`.
- LLM live runs use the cheapest model that exercises the path; keep each live run to a handful of requests.
- For an end-to-end answer check, use the `live-answer-test` skill. It plays a spoken question and posts a synthetic brightness-up, so nobody needs to be at the Mac.

## Subagent model

All subagents and workers run on Sonnet. Always pass `--model sonnet` to `orca orchestration worker-start` and `model: "sonnet"` to the Agent tool. Never use `subagent_type: "fork"`, because forks always inherit the coordinator's model.