# Tasks

## 1. Project setup

- [x] 1.1 Create `pyproject.toml` (package `cluelee`, src layout, Python 3.12, `cluelee` console script), `.python-version`, `uv.lock`; verify `uv sync` succeeds and `uv run cluelee --help` prints the command list
- [x] 1.2 Add every dependency the feature changes need so parallel workers never edit `pyproject.toml`/`uv.lock`: pyobjc-core, pyobjc-framework-{Cocoa,Quartz,ScreenCaptureKit,AVFoundation,WebKit,Vision,ServiceManagement}, pydantic, pydantic-settings, typer, keyring, structlog, litellm, numpy, soxr, silero-vad, onnxruntime, mlx-whisper, websockets; extra `cpu-whisper` = faster-whisper; dev: ruff, mypy, pytest, pytest-asyncio, aiohttp, py2app; verify `uv run python -c "import AppKit, Quartz, ScreenCaptureKit"` succeeds
- [x] 1.3 Add `Makefile` with `verify` (ruff check, ruff format --check, mypy --strict src, pytest), `test`, `run`, `fmt`; verify `make verify` passes on the empty skeleton
- [x] 1.4 Add `.github/workflows/ci.yml` running `make verify` on `macos-latest`; verify with `act -l` or by YAML lint that the job is well-formed

## 2. Core contracts

- [x] 2.1 Implement `core/types.py` and `core/ports.py` exactly as listed in design.md; verify `mypy --strict` passes and a test asserts each fake in `core/fakes.py` satisfies its Protocol (`isinstance` with `runtime_checkable`)
- [x] 2.2 Implement `core/events.py` bus (thread-safe publish/subscribe, `call_on_main` hook injectable for tests); verify with unit tests for cross-thread publish and handler exception isolation
- [x] 2.3 Implement `core/fakes.py` (scriptable fake per port, e.g. `FakeLLM(chunks=[...])`, `FakeTrigger.fire("answer")`); verify with unit tests
- [x] 2.4 Create empty feature packages `llm/ audio/ transcribe/ trigger/ overlay/ screen/` each with `__init__.py` and a one-line docstring naming the owning change; verify import succeeds

## 3. Configuration

- [x] 3.1 Implement `config.py` (sections `llm`, `transcription`, `audio`, `hotkeys`, `overlay`, `screen`, `privacy`) with layered sources; verify unit tests for each scenario in `specs/app-config/spec.md` (no file, env override, local model, unknown engine)
- [x] 3.2 Reject `api_key` fields in the file; implement secret lookup (env → keyring) and `cluelee secrets set <provider>`; verify tests for rejection and redacted `config show` output
- [x] 3.3 Add `config.example.toml` with every setting commented; verify a test loads it without error

## 4. CLI, logging, docs

- [x] 4.1 Implement `cli.py`: `run` (prints "not wired yet" until assistant-flow), `config show`, `doctor`, `secrets set`. Feature sub-commands are auto-registered from `cluelee.<feature>.cli:app` when that module exists, and doctor checks from a `cluelee.<feature>.doctor:CHECKS` list, so feature changes never edit `cli.py`; verify `uv run cluelee config show` output in a CLI test
- [x] 4.2 Structured logging to stderr; secrets redacted by a log processor; verify a test that logging a dict containing an API key prints `***`
- [x] 4.3 Write `README.md` (what it is, setup with uv, config, model examples for Claude/DeepSeek/OpenAI/Ollama, architecture diagram of ports, and links to `docs/{llm,transcription,hotkeys,overlay,screen}.md` which this task creates as one-line stubs owned by the feature changes); verify setup commands run as written
- [x] 4.4 Add `.claude/skills/macos-live-check/SKILL.md` describing `CLUELEE_LIVE=1 uv run pytest -m live`, which permission each live test needs, and how to grant it to the terminal app; verify the file exists and is referenced from README

## 5. E2E verification

- [x] 5.1 Run `make verify` from a clean clone (`git clone . /tmp/x && cd /tmp/x && uv sync --frozen && make verify`) and paste the tail into the PR
- [x] 5.2 Run `uv run cluelee config show` with `CLUELEE_LLM__MODEL=deepseek/deepseek-chat` and confirm the override and redaction appear; paste output into the PR
