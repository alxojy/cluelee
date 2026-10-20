.PHONY: verify test run fmt app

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

# Standalone, ad-hoc signed app bundle (no Dock icon). Keep the bundle id and path stable so
# macOS keeps its permission grants; they are lost whenever the signature changes.
app:
	rm -rf build dist
	# Run from packaging/: py2app refuses a project whose pyproject.toml declares dependencies.
	cd packaging && uv run --project .. python setup.py py2app --dist-dir ../dist --bdist-base ../build
	plutil -replace LSUIElement -integer 1 dist/Cluelee.app/Contents/Info.plist
	codesign --force --deep --sign - dist/Cluelee.app
	plutil -p dist/Cluelee.app/Contents/Info.plist | grep -E "LSUIElement|CFBundleIdentifier"
