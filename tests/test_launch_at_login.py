from unittest.mock import MagicMock

import pytest

from cluelee.app import SM_STATUS_ENABLED, set_launch_at_login
from cluelee.logging import configure_logging


@pytest.fixture(autouse=True)
def _fresh_logging() -> None:
    # structlog caches the stderr of whichever test configured it last (often closed by now).
    configure_logging()


def service(status: int, ok: bool = True) -> MagicMock:
    m = MagicMock()
    m.status.return_value = status
    m.registerAndReturnError_.return_value = (ok, None if ok else "boom")
    m.unregisterAndReturnError_.return_value = (ok, None if ok else "boom")
    return m


def test_enable_registers():
    s = service(0)
    assert set_launch_at_login(True, s)
    s.registerAndReturnError_.assert_called_once_with(None)
    s.unregisterAndReturnError_.assert_not_called()


def test_disable_unregisters():
    s = service(SM_STATUS_ENABLED)
    assert set_launch_at_login(False, s)
    s.unregisterAndReturnError_.assert_called_once_with(None)


def test_already_in_desired_state_is_a_noop():
    for enabled, status in ((True, SM_STATUS_ENABLED), (False, 0)):
        s = service(status)
        assert set_launch_at_login(enabled, s)
        s.registerAndReturnError_.assert_not_called()
        s.unregisterAndReturnError_.assert_not_called()


def test_failure_is_reported_not_raised():
    assert set_launch_at_login(True, service(0, ok=False)) is False
