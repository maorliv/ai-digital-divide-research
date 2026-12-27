"""Signed, identity-only participant credential (Spec 02 design, "Credential", DD-3).

Form: `v1.<payload>.<signature>`, both parts unpadded base64url. The payload is JSON with the
version, `sub` (participant id), `iat` and `exp` in whole seconds from the injectable clock.
The signature is HMAC-SHA256 over `v1.<payload>`. Nothing is stored, so nothing can be revoked
before expiry. Any failed check raises `InvalidCredential` with no hint of which check failed,
and neither the credential nor the secret is ever logged.
"""

import base64
import binascii
import hashlib
import hmac
import json
from datetime import timedelta

from app.core.clock import Clock
from app.core.config import Settings
from app.core.ids import EntityId
from app.modules.participants.errors import InvalidCredential

VERSION = "v1"
LIFETIME = timedelta(hours=24)
MIN_SECRET_BYTES = 32


class CredentialSecretError(RuntimeError):
    """The signing secret is missing or too short. The message never contains the secret."""


def validate_secret(secret: str) -> bytes:
    encoded = secret.encode("utf-8")
    if len(encoded) < MIN_SECRET_BYTES:
        raise CredentialSecretError(
            f"PARTICIPANT_CREDENTIAL_SECRET must be at least {MIN_SECRET_BYTES} bytes"
        )
    return encoded


def ensure_secret_configured(settings: Settings) -> None:
    """Startup check: refuse to run without a valid secret, except in the test environment."""
    if settings.app_env == "test":
        return
    validate_secret(settings.participant_credential_secret)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    if _b64(raw) != text:  # reject non-canonical encodings of the same bytes
        raise ValueError
    return raw


def _sign(secret: bytes, signing_input: str) -> bytes:
    return hmac.new(secret, signing_input.encode("ascii"), hashlib.sha256).digest()


def issue_credential(secret: str, clock: Clock, participant_id: EntityId) -> str:
    key = validate_secret(secret)
    issued = int(clock.now().timestamp())
    payload = {
        "v": 1,
        "sub": str(participant_id),
        "iat": issued,
        "exp": issued + int(LIFETIME.total_seconds()),
    }
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signing_input = f"{VERSION}.{body}"
    return f"{signing_input}.{_b64(_sign(key, signing_input))}"


def verify_credential(secret: str, clock: Clock, credential: str) -> EntityId:
    """Return the participant id, or raise `InvalidCredential` for any failure."""
    try:
        key = validate_secret(secret)
        version, body, signature = credential.split(".")
        if version != VERSION:
            raise InvalidCredential
        given = _unb64(signature)
        if not hmac.compare_digest(given, _sign(key, f"{version}.{body}")):
            raise InvalidCredential
        payload = json.loads(_unb64(body))
        if payload["v"] != 1:
            raise InvalidCredential
        expires = payload["exp"]
        if isinstance(expires, bool) or not isinstance(expires, int):
            raise InvalidCredential
        if int(clock.now().timestamp()) >= expires:
            raise InvalidCredential
        return EntityId(payload["sub"])
    except InvalidCredential:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, binascii.Error, CredentialSecretError):
        raise InvalidCredential from None
