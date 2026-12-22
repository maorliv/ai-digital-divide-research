import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_release_scope_defaults_to_minimum(monkeypatch):
    monkeypatch.delenv("RELEASE_SCOPE", raising=False)
    assert Settings(_env_file=None).release_scope == "minimum"


def test_release_scope_accepts_full(monkeypatch):
    monkeypatch.setenv("RELEASE_SCOPE", "full")
    assert Settings(_env_file=None).release_scope == "full"


def test_release_scope_rejects_unknown_value(monkeypatch):
    monkeypatch.setenv("RELEASE_SCOPE", "other")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
