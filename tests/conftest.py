import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from cluelee import config
from cluelee.overlay import panel


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("CLUELEE_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live check; set CLUELEE_LIVE=1")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Keep the developer's real config, secrets.ini, API-key env vars and Keychain out of tests."""
    for key in list(os.environ):
        if key.startswith("CLUELEE_") or key.endswith("_API_KEY"):
            monkeypatch.delenv(key)
    missing = tmp_path / "isolated-config" / "config.toml"
    monkeypatch.setattr(config, "DEFAULT_CONFIG_PATH", missing)
    monkeypatch.setenv("CLUELEE_SECRETS_FILE", str(tmp_path / "isolated-secrets.ini"))
    monkeypatch.setattr(config.keyring, "get_password", lambda *_: None)
    monkeypatch.setenv("CLUELEE_SUPPORT_DIR", str(tmp_path / "isolated-support"))
    monkeypatch.setattr(panel, "remove_legacy_defaults", lambda: None)
    token = config._config_path.set(missing)
    yield
    config._config_path.reset(token)
