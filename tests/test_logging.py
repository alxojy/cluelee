import pytest

from cluelee.logging import configure_logging


def test_api_key_redacted(capsys: pytest.CaptureFixture[str]) -> None:
    import structlog

    configure_logging()
    structlog.get_logger().info("cfg", data={"api_key": "sk-secret", "model": "m"})
    err = capsys.readouterr().err
    assert "***" in err and "sk-secret" not in err and "'model': 'm'" in err
