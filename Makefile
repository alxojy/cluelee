.PHONY: verify test run fmt

verify:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy --strict src
	uv run pytest

test:
	uv run pytest

run:
	uv run cluelee run

fmt:
	uv run ruff check --fix .
	uv run ruff format .
