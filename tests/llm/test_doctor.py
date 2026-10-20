import pytest

from cluelee.llm.doctor import CHECKS


def test_key_found(monkeypatch: pytest.MonkeyPatch) -> None:
    ok, detail = CHECKS[0].run()  # conftest provides ANTHROPIC_API_KEY
    assert ok and "env" in detail


def test_key_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setattr("cluelee.llm.doctor.get_secret", lambda p: (None, "missing"))
    ok, detail = CHECKS[0].run()
    assert not ok and "cluelee secrets set anthropic" in detail
