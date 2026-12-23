import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from app.modules.experiments.assignment import commit_assignment, get_assignment_preview
from app.modules.experiments.errors import (
    ConfirmationRequired,
    ConfirmationStale,
    PathNotAssignable,
    PathNotFound,
    PathNotInExperiment,
)
from app.modules.experiments.path_rules import (
    ACTIVITY_CONDITION_NOT_SELECTED,
    ACTIVITY_VARIANT_NOT_SELECTED,
    PATH_HAS_NO_ACTIVITIES,
    VARIANT_CONTENT_INCOMPLETE,
)
from tests.integration.experiments.conftest import BASE
from tests.integration.experiments.test_assignment_preview import _path, _setup, _stored


def _good_path(client, experiment, complete, conditions, name="good"):
    return _path(
        client,
        experiment,
        name,
        [{"task_variant_id": complete, "condition_id": conditions["ai"]}],
    )


def _row(session, experiment):
    return session.execute(
        text("SELECT revision, updated_at, frozen_at, definition_ref FROM experiments WHERE id=:i"),
        {"i": experiment},
    ).one()


def _commit(session, experiment, path, confirmation, clock=None):
    return commit_assignment(
        session,
        expected_experiment_id=uuid.UUID(experiment),
        path_id=uuid.UUID(path),
        confirmation=confirmation,
        clock=clock,
    )


class RecordingSession:
    """Wraps the three session-ending calls of a Session and records any use."""

    def __init__(self, session):
        self.calls: list[str] = []
        for name in ("commit", "rollback", "close"):
            setattr(session, name, self._recorder(getattr(session, name), name))

    def _recorder(self, original, name):
        def record(*args, **kwargs):
            self.calls.append(name)
            return original(*args, **kwargs)

        return record


def test_first_commit_freezes_with_clock_time_and_a_reference_and_keeps_revision(
    client, schema_session, clock
):
    experiment, complete, _, conditions = _setup(client)
    path = _good_path(client, experiment, complete, conditions)
    confirmation = get_assignment_preview(schema_session, experiment).confirmation
    before = _row(schema_session, experiment)
    assert before.definition_ref is None
    recorder = RecordingSession(schema_session)

    result = _commit(schema_session, experiment, path, confirmation, clock)

    after = _row(schema_session, experiment)
    assert recorder.calls == []
    assert result.experiment_id == uuid.UUID(experiment)
    assert result.definition_ref == after.definition_ref
    assert after.frozen_at == datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    assert (after.revision, after.updated_at) == (before.revision, before.updated_at)
    preview = get_assignment_preview(schema_session, experiment)
    assert preview.frozen is True
    assert preview.confirmation == confirmation


def test_repeated_commit_returns_the_same_reference_and_writes_nothing(
    client, schema_session, clock
):
    experiment, complete, _, conditions = _setup(client)
    path = _good_path(client, experiment, complete, conditions)
    confirmation = get_assignment_preview(schema_session, experiment).confirmation
    first = _commit(schema_session, experiment, path, confirmation, clock)
    frozen = _row(schema_session, experiment)
    clock.set(datetime(2026, 2, 1, tzinfo=UTC))

    again = [
        _commit(schema_session, experiment, path, None, clock),
        _commit(schema_session, experiment, path, confirmation, clock),
    ]

    assert all(r.definition_ref == first.definition_ref for r in again)
    assert _row(schema_session, experiment) == frozen


def test_frozen_experiment_with_a_stale_confirmation_writes_nothing(client, schema_session, clock):
    experiment, complete, _, conditions = _setup(client)
    path = _good_path(client, experiment, complete, conditions)
    confirmation = get_assignment_preview(schema_session, experiment).confirmation
    _commit(schema_session, experiment, path, confirmation, clock)
    frozen = _row(schema_session, experiment)

    with pytest.raises(ConfirmationStale):
        _commit(schema_session, experiment, path, f"{experiment}:99", clock)

    assert _row(schema_session, experiment) == frozen


def test_commit_for_a_path_of_another_experiment_freezes_nothing(client, schema_session, clock):
    experiment, complete, _, conditions = _setup(client)
    path = _good_path(client, experiment, complete, conditions)
    other, other_complete, _, other_conditions = _setup(client)
    other_path = _good_path(client, other, other_complete, other_conditions)
    confirmation = get_assignment_preview(schema_session, experiment).confirmation

    with pytest.raises(PathNotInExperiment):
        _commit(schema_session, experiment, other_path, confirmation, clock)

    assert _row(schema_session, experiment).frozen_at is None
    assert _row(schema_session, other).frozen_at is None
    assert path != other_path


def test_unknown_path_is_not_found(client, schema_session, clock):
    experiment, *_ = _setup(client)
    with pytest.raises(PathNotFound):
        _commit(schema_session, experiment, str(uuid.uuid4()), None, clock)


def test_missing_and_stale_confirmations_are_rejected_without_a_write(
    client, schema_session, clock
):
    experiment, complete, _, conditions = _setup(client)
    path = _good_path(client, experiment, complete, conditions)
    before = _row(schema_session, experiment)

    with pytest.raises(ConfirmationRequired):
        _commit(schema_session, experiment, path, None, clock)
    with pytest.raises(ConfirmationStale):
        _commit(schema_session, experiment, path, f"{experiment}:{before.revision + 1}", clock)

    assert _row(schema_session, experiment) == before


@pytest.mark.parametrize(
    ("activities", "code"),
    [
        ([], PATH_HAS_NO_ACTIVITIES),
        ([{}], ACTIVITY_VARIANT_NOT_SELECTED),
        ([{"task_variant_id": "V"}], ACTIVITY_CONDITION_NOT_SELECTED),
        ([{"task_variant_id": "I", "condition_id": "ai"}], VARIANT_CONTENT_INCOMPLETE),
    ],
)
def test_not_assignable_path_is_rejected_with_its_code_even_with_a_stale_confirmation(
    client, schema_session, clock, activities, code
):
    experiment, complete, incomplete, conditions = _setup(client)
    ids = {"V": complete, "I": incomplete, "ai": conditions["ai"]}
    activities = [{k: ids.get(v, v) for k, v in a.items()} for a in activities]
    path = _path(client, experiment, "bad", activities)
    before = _row(schema_session, experiment)

    # Precedence (P5): the broken path wins over a stale or missing confirmation.
    for confirmation in (f"{experiment}:99", None):
        with pytest.raises(PathNotAssignable) as caught:
            _commit(schema_session, experiment, path, confirmation, clock)
        assert caught.value.reason == code

    assert _row(schema_session, experiment) == before


def test_frozen_values_never_change_and_edits_are_refused_afterwards(client, schema_session, clock):
    experiment, complete, _, conditions = _setup(client)
    path = _good_path(client, experiment, complete, conditions)
    confirmation = get_assignment_preview(schema_session, experiment).confirmation
    first = _commit(schema_session, experiment, path, confirmation, clock)
    # The caller (participants) commits; the route's rollback below must not undo the freeze.
    schema_session.commit()
    frozen = _row(schema_session, experiment)

    clock.set(datetime(2027, 1, 1, tzinfo=UTC))
    _commit(schema_session, experiment, path, confirmation, clock)
    response = client.patch(f"{BASE}/experiments/{experiment}", json={"name": "changed"})

    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "EXPERIMENT_FROZEN"}}
    assert _row(schema_session, experiment) == frozen
    assert _stored(schema_session, experiment).frozen_at == frozen.frozen_at
    assert frozen.definition_ref == first.definition_ref


def test_commit_restores_the_callers_lock_timeout(client, schema_session, clock):
    experiment, complete, _, conditions = _setup(client)
    path = _good_path(client, experiment, complete, conditions)
    confirmation = get_assignment_preview(schema_session, experiment).confirmation
    before = schema_session.execute(text("SELECT current_setting('lock_timeout')")).scalar_one()

    _commit(schema_session, experiment, path, confirmation, clock)

    after = schema_session.execute(text("SELECT current_setting('lock_timeout')")).scalar_one()
    assert after == before
