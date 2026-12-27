import base64
import json
from datetime import UTC, datetime, timedelta

import pytest

from app.core.clock import FixedClock
from app.core.config import Settings
from app.core.ids import new_id
from app.modules.participants.credentials import (
    CredentialSecretError,
    ensure_secret_configured,
    issue_credential,
    verify_credential,
)
from app.modules.participants.errors import InvalidCredential

SECRET = "s" * 32
OTHER_SECRET = "o" * 32


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


@pytest.fixture
def pid():
    return new_id()


def test_round_trip_returns_the_participant_id(clock, pid):
    assert verify_credential(SECRET, clock, issue_credential(SECRET, clock, pid)) == pid


@pytest.mark.parametrize("part", [0, 1, 2])
def test_tampering_with_any_part_is_invalid(clock, pid, part):
    parts = issue_credential(SECRET, clock, pid).split(".")
    parts[part] = parts[part][:-2] + ("AA" if parts[part][-2:] != "AA" else "BB")
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, ".".join(parts))


def test_payload_swapped_for_another_participant_is_invalid(clock, pid):
    first = issue_credential(SECRET, clock, pid).split(".")
    second = issue_credential(SECRET, clock, new_id()).split(".")
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, ".".join([first[0], second[1], first[2]]))


@pytest.mark.parametrize("cut", [1, 5, 40])
def test_truncation_is_invalid(clock, pid, cut):
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, issue_credential(SECRET, clock, pid)[:-cut])


@pytest.mark.parametrize("value", ["", "v1", "v1.a", "v1.a.b.c", "....", "v1.é.é", None, 5])
def test_malformed_values_are_invalid(clock, value):
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, value)


def test_wrong_version_is_invalid_even_with_a_valid_signature(clock, pid):
    token = issue_credential(SECRET, clock, pid)
    _, body, _ = token.split(".")
    import hashlib
    import hmac

    signed = f"v2.{body}"
    sig = _b64(hmac.new(SECRET.encode(), signed.encode(), hashlib.sha256).digest())
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, f"{signed}.{sig}")


def test_payload_version_mismatch_is_invalid(clock, pid):
    import hashlib
    import hmac

    payload = {"v": 2, "sub": str(pid), "iat": 0, "exp": 10**12}
    body = _b64(json.dumps(payload).encode())
    sig = _b64(hmac.new(SECRET.encode(), f"v1.{body}".encode(), hashlib.sha256).digest())
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, f"v1.{body}.{sig}")


def test_expiry_boundary_on_the_injectable_clock(pid):
    issued = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    clock = FixedClock(issued)
    token = issue_credential(SECRET, clock, pid)
    clock.set(issued + timedelta(hours=24) - timedelta(seconds=1))
    assert verify_credential(SECRET, clock, token) == pid
    clock.set(issued + timedelta(hours=24))
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, token)


def test_signature_from_another_secret_is_invalid(clock, pid):
    with pytest.raises(InvalidCredential):
        verify_credential(SECRET, clock, issue_credential(OTHER_SECRET, clock, pid))


def test_a_later_credential_does_not_invalidate_an_earlier_one(clock, pid):
    first = issue_credential(SECRET, clock, pid)
    clock.set(clock.now() + timedelta(seconds=5))
    issue_credential(SECRET, clock, pid)
    assert verify_credential(SECRET, clock, first) == pid


def test_credential_carries_identity_only(clock, pid):
    body = issue_credential(SECRET, clock, pid).split(".")[1]
    payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    assert set(payload) == {"v", "sub", "iat", "exp"}


def test_short_secret_is_rejected_when_issuing_and_verifying(clock, pid):
    with pytest.raises(CredentialSecretError):
        issue_credential("short", clock, pid)
    with pytest.raises(InvalidCredential):
        verify_credential("short", clock, "v1.a.b")


def test_startup_refuses_a_missing_or_short_secret_outside_tests():
    for env in (None, "development", "demo", "research"):
        for secret in ("", "x" * 31):
            settings = Settings(_env_file=None, app_env=env, participant_credential_secret=secret)
            with pytest.raises(CredentialSecretError) as raised:
                ensure_secret_configured(settings)
            assert secret not in str(raised.value) or secret == ""


def test_startup_accepts_a_long_secret_and_tolerates_none_in_tests():
    ensure_secret_configured(
        Settings(_env_file=None, app_env="development", participant_credential_secret=SECRET)
    )
    ensure_secret_configured(Settings(_env_file=None, app_env="test"))


def test_invalid_credential_message_does_not_expose_the_value(clock, pid, caplog):
    token = issue_credential(SECRET, clock, pid)
    with caplog.at_level("DEBUG"), pytest.raises(InvalidCredential) as raised:
        verify_credential(SECRET, clock, token + "x")
    assert token not in str(raised.value) and token not in caplog.text


def test_application_startup_refuses_a_short_secret(monkeypatch):
    from fastapi.testclient import TestClient

    import app.main as main

    monkeypatch.setattr(
        main,
        "get_settings",
        lambda: Settings(_env_file=None, app_env="development", participant_credential_secret="x"),
    )
    with pytest.raises(CredentialSecretError), TestClient(main.app):
        pass
