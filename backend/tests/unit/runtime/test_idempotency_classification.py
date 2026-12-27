"""Idempotency classification (Spec 03 task 4.1; Requirements 6.4, 6.5, 6.9)."""

import pytest

from app.core.ids import new_id
from app.modules.runtime.idempotency import SubmissionOutcome as O
from app.modules.runtime.idempotency import classify_submission, content_sha256

KEY, OTHER = new_id(), new_id()
H, OTHER_H = content_sha256("text"), content_sha256("other")


@pytest.mark.parametrize(
    ("state", "stored_key", "stored_hash", "request_key", "request_hash", "expected"),
    [
        ("in_progress", None, None, KEY, H, O.CONFIRM),
        # A key used by an attempt that did not confirm is not stored, so it can be reused.
        ("in_progress", None, None, KEY, OTHER_H, O.CONFIRM),
        ("completed", KEY, H, KEY, H, O.REPLAY),
        ("completed", KEY, H, KEY, OTHER_H, O.KEY_REUSE),
        ("completed", KEY, H, OTHER, H, O.ALREADY_SUBMITTED),
        ("completed", KEY, H, OTHER, OTHER_H, O.ALREADY_SUBMITTED),
        ("not_started", None, None, KEY, H, O.NOT_CURRENT),
        ("timed_out", None, None, KEY, H, O.CLOSED),
        ("incomplete", None, None, KEY, H, O.CLOSED),
        ("failed", None, None, KEY, H, O.CLOSED),
    ],
)
def test_classification_table(state, stored_key, stored_hash, request_key, request_hash, expected):
    assert (
        classify_submission(state, stored_key, stored_hash, request_key, request_hash) is expected
    )


def test_hash_is_of_the_text_as_received():
    assert content_sha256("a ") != content_sha256("a")
    assert len(content_sha256("")) == 64
