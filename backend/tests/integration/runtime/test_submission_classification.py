"""`POST /activities/{activity_id}/submission` request handling and classification (Spec 03 task
4.1; Requirements 2.8, 6.1, 6.4, 6.5, 6.9). Confirmation itself is Task 4.2."""

import pytest
from sqlalchemy import func, select

from app.core.ids import new_id
from app.modules.runtime.idempotency import content_sha256
from app.modules.runtime.models import Participation, Submission
from tests.integration.runtime.test_start_activity import (
    Flow,
    _rows,
    _start,
)
from tests.integration.runtime.test_start_activity import flow as flow  # noqa: F401

KEY = new_id()


def _url(activity_id) -> str:
    return f"/api/v1/runtime/activities/{activity_id}/submission"


def _submit(client, flow: Flow, activity_id, text="answer", key=KEY, headers=None):
    h = {"Authorization": f"Bearer {flow.credential}"}
    if key is not None:
        h["Idempotency-Key"] = str(key)
    h.update(headers or {})
    return client.post(_url(activity_id), json={"raw_output": text}, headers=h)


def _confirm_stored(db, activity_position, text="answer", key=KEY):
    """Stand-in for a confirmed submission, which Task 4.2 creates."""
    row = _rows(db)[activity_position - 1]
    row.state = "completed"
    row.ended_at = row.started_at
    row.duration_ms = 0
    db.add(
        Submission(
            activity_progress_id=row.id,
            participant_id=_pid(db, row),
            activity_id=row.activity_id,
            raw_output=text,
            submitted_at=row.started_at,
            idempotency_key=key,
            content_sha256=content_sha256(text),
        )
    )
    db.commit()


def _pid(db, row):
    return db.get_one(Participation, row.participation_id).participant_id


def _count(db) -> int:
    return db.scalar(select(func.count()).select_from(Submission))


def test_missing_header_is_rejected_and_nothing_changes(client, session, flow):  # noqa: F811
    _start(client, flow)
    response = _submit(client, flow, flow.id(1), key=None)
    assert response.status_code == 422
    assert _count(session) == 0


def test_invalid_credential_is_denied(client, flow):  # noqa: F811
    _start(client, flow)
    response = client.post(
        _url(flow.id(1)),
        json={"raw_output": "x"},
        headers={"Authorization": "Bearer nope", "Idempotency-Key": str(KEY)},
    )
    assert response.status_code == 401


def test_activity_not_on_path_is_forbidden(client, session, flow):  # noqa: F811
    _start(client, flow)
    response = _submit(client, flow, new_id())
    assert response.status_code == 403
    assert response.json()["detail"] == {"code": "activity_not_on_path"}


def test_not_started_activity_is_rejected_as_not_current(client, session, flow):  # noqa: F811
    _start(client, flow)
    response = _submit(client, flow, flow.id(2))
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "activity_changed"
    assert detail["session"]["current_activity_id"] == str(flow.id(1))
    assert _count(session) == 0


def test_replay_returns_the_original_result_and_writes_nothing(client, session, flow):  # noqa: F811
    _start(client, flow)
    _confirm_stored(session, 1)
    before = session.scalar(select(Submission))
    response = _submit(client, flow, flow.id(1))
    assert response.status_code == 200
    assert response.json() == {
        "submission_id": str(before.submission_id),
        "activity_id": str(flow.id(1)),
    }
    assert _count(session) == 1


def test_same_key_with_different_text_is_key_reuse(client, session, flow):  # noqa: F811
    _start(client, flow)
    _confirm_stored(session, 1)
    response = _submit(client, flow, flow.id(1), text="changed")
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "idempotency_key_reuse"}
    session.expire_all()
    assert session.scalar(select(Submission)).raw_output == "answer"


@pytest.mark.parametrize("text", ["answer", "another"])
def test_different_key_after_confirmation_is_already_submitted(client, session, flow, text):  # noqa: F811
    _start(client, flow)
    _confirm_stored(session, 1)
    response = _submit(client, flow, flow.id(1), text=text, key=new_id())
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "already_submitted"}
    assert _count(session) == 1
