"""Idempotency classification of a submission request (design, Submit sequence step 4)."""

import hashlib
from enum import StrEnum

from app.core.ids import EntityId


class SubmissionOutcome(StrEnum):
    CONFIRM = "confirm"
    REPLAY = "replay"
    KEY_REUSE = "idempotency_key_reuse"
    ALREADY_SUBMITTED = "already_submitted"
    NOT_CURRENT = "not_current"
    CLOSED = "closed"


def content_sha256(raw_output: str) -> str:
    """Hash of the text as received, so no normalization can make two texts equal."""
    return hashlib.sha256(raw_output.encode("utf-8")).hexdigest()


def classify_submission(
    state: str,
    stored_key: EntityId | None,
    stored_hash: str | None,
    request_key: EntityId,
    request_hash: str,
) -> SubmissionOutcome:
    """Map the locked activity state and the confirmed submission's key and hash to a result.

    The stored key and hash belong to the confirmed submission only: an attempt that did not
    confirm stores none, so its key may be used again (design, Submit sequence step 6).
    """
    if state == "in_progress":
        return SubmissionOutcome.CONFIRM
    if state == "completed":
        if stored_key is None or stored_key != request_key:
            return SubmissionOutcome.ALREADY_SUBMITTED
        if stored_hash == request_hash:
            return SubmissionOutcome.REPLAY
        return SubmissionOutcome.KEY_REUSE
    if state == "not_started":
        return SubmissionOutcome.NOT_CURRENT
    return SubmissionOutcome.CLOSED
