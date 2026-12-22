"""Raw-SQL checks that the database itself rejects invalid runtime rows (Spec 03, task 1.2).

These tests cover the database backstops only. The service-level at-most-one in_progress
test under concurrent starts stays a Batch 3 requirement (task 3.2).
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
LATER_STATES = ("in_progress", "completed", "timed_out", "incomplete", "failed")
SINGLE_IN_PROGRESS_INDEX = "uq_activity_progress_single_in_progress"


@pytest.fixture
def conn(db_connection):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    return db_connection


def _insert_participation(conn, **overrides) -> uuid.UUID:
    row = {
        "id": uuid.uuid4(),
        "participant_id": uuid.uuid4(),
        "experiment_id": uuid.uuid4(),
        "path_id": uuid.uuid4(),
        "definition_ref": uuid.uuid4(),
        "locked_at": T0,
        "session_finished_at": None,
    } | overrides
    conn.execute(
        text(
            "INSERT INTO participation (id, participant_id, experiment_id, path_id,"
            " definition_ref, locked_at, session_finished_at) VALUES (:id, :participant_id,"
            " :experiment_id, :path_id, :definition_ref, :locked_at, :session_finished_at)"
        ),
        row,
    )
    return row["id"]


def _insert_activity(conn, participation_id, **overrides) -> uuid.UUID:
    row = {
        "id": uuid.uuid4(),
        "participation_id": participation_id,
        "activity_id": uuid.uuid4(),
        "position": 1,
        "task_id": uuid.uuid4(),
        "task_variant_id": uuid.uuid4(),
        "condition_id": uuid.uuid4(),
        "ai_access_allowed": False,
        "state": "not_started",
        "started_at": None,
        "ended_at": None,
        "duration_ms": None,
    } | overrides
    conn.execute(
        text(
            "INSERT INTO activity_progress (id, participation_id, activity_id, position,"
            " task_id, task_variant_id, condition_id, ai_access_allowed, state, started_at,"
            " ended_at, duration_ms) VALUES (:id, :participation_id, :activity_id, :position,"
            " :task_id, :task_variant_id, :condition_id, :ai_access_allowed, :state,"
            " :started_at, :ended_at, :duration_ms)"
        ),
        row,
    )
    return row["id"]


def _insert_submission(conn, activity_progress_id, participant_id, activity_id) -> None:
    conn.execute(
        text(
            "INSERT INTO submission (id, submission_id, activity_progress_id, participant_id,"
            " activity_id, raw_output, submitted_at, idempotency_key, content_sha256)"
            " VALUES (:id, :submission_id, :activity_progress_id, :participant_id,"
            " :activity_id, 'answer', :submitted_at, :key, :sha)"
        ),
        {
            "id": uuid.uuid4(),
            "submission_id": uuid.uuid4(),
            "activity_progress_id": activity_progress_id,
            "participant_id": participant_id,
            "activity_id": activity_id,
            "submitted_at": T0,
            "key": uuid.uuid4(),
            "sha": "0" * 64,
        },
    )


def _completed(**overrides) -> dict:
    return {
        "state": "completed",
        "started_at": T0,
        "ended_at": T0 + timedelta(seconds=5),
        "duration_ms": 5000,
    } | overrides


def _assert_rejected(conn, constraint: str, action) -> None:
    with pytest.raises(IntegrityError) as exc:
        with conn.begin_nested():
            action()
    assert exc.value.orig.diag.constraint_name == constraint


def _update_activity(conn, activity_row_id, **values) -> None:
    assignments = ", ".join(f"{column} = :{column}" for column in values)
    conn.execute(
        text(f"UPDATE activity_progress SET {assignments} WHERE id = :row_id"),
        values | {"row_id": activity_row_id},
    )


# Valid rows


def test_valid_rows_are_accepted_and_absent_end_values_stay_null(conn):
    participation = _insert_participation(conn, session_finished_at=T0)
    _insert_activity(conn, participation, position=1, **_completed(ended_at=T0, duration_ms=0))
    in_progress = _insert_activity(
        conn, participation, position=2, state="in_progress", started_at=T0
    )
    _insert_activity(conn, participation, position=3)

    row = conn.execute(
        text("SELECT ended_at, duration_ms FROM activity_progress WHERE id = :id"),
        {"id": in_progress},
    ).one()
    assert row.ended_at is None
    assert row.duration_ms is None


# Inserts


def test_insert_with_unknown_state_is_rejected(conn):
    participation = _insert_participation(conn)
    _assert_rejected(
        conn,
        "ck_activity_progress_state_valid",
        lambda: _insert_activity(conn, participation, state="paused", started_at=T0),
    )


@pytest.mark.parametrize("state", LATER_STATES)
def test_insert_of_started_state_without_started_at_is_rejected(conn, state):
    participation = _insert_participation(conn)
    values = {"state": state}
    if state == "completed":
        values |= {"ended_at": T0, "duration_ms": 0}
    _assert_rejected(
        conn,
        "ck_activity_progress_started_requires_started_at",
        lambda: _insert_activity(conn, participation, **values),
    )


@pytest.mark.parametrize("missing", ["ended_at", "duration_ms"])
def test_insert_of_completed_without_end_values_is_rejected(conn, missing):
    participation = _insert_participation(conn)
    _assert_rejected(
        conn,
        "ck_activity_progress_completed_requires_end",
        lambda: _insert_activity(conn, participation, **_completed(**{missing: None})),
    )


def test_insert_with_negative_duration_is_rejected(conn):
    participation = _insert_participation(conn)
    _assert_rejected(
        conn,
        "ck_activity_progress_duration_not_negative",
        lambda: _insert_activity(conn, participation, **_completed(duration_ms=-1)),
    )


def test_insert_with_end_before_start_is_rejected(conn):
    participation = _insert_participation(conn)
    _assert_rejected(
        conn,
        "ck_activity_progress_ended_not_before_started",
        lambda: _insert_activity(
            conn, participation, **_completed(ended_at=T0 - timedelta(milliseconds=1))
        ),
    )


def test_insert_with_session_finished_before_lock_is_rejected(conn):
    _assert_rejected(
        conn,
        "ck_participation_session_finished_not_before_locked",
        lambda: _insert_participation(conn, session_finished_at=T0 - timedelta(milliseconds=1)),
    )


# Updates


@pytest.mark.parametrize(
    ("constraint", "values"),
    [
        ("ck_activity_progress_state_valid", {"state": "paused"}),
        ("ck_activity_progress_started_requires_started_at", {"started_at": None}),
        ("ck_activity_progress_completed_requires_end", {"ended_at": None}),
        ("ck_activity_progress_completed_requires_end", {"duration_ms": None}),
        ("ck_activity_progress_duration_not_negative", {"duration_ms": -1}),
        (
            "ck_activity_progress_ended_not_before_started",
            {"ended_at": T0 - timedelta(milliseconds=1)},
        ),
    ],
)
def test_update_of_completed_row_to_invalid_values_is_rejected(conn, constraint, values):
    participation = _insert_participation(conn)
    activity = _insert_activity(conn, participation, **_completed())
    _assert_rejected(conn, constraint, lambda: _update_activity(conn, activity, **values))


def test_update_to_in_progress_without_started_at_is_rejected(conn):
    participation = _insert_participation(conn)
    activity = _insert_activity(conn, participation)
    _assert_rejected(
        conn,
        "ck_activity_progress_started_requires_started_at",
        lambda: _update_activity(conn, activity, state="in_progress"),
    )


def test_update_to_completed_without_end_values_is_rejected(conn):
    participation = _insert_participation(conn)
    activity = _insert_activity(conn, participation, state="in_progress", started_at=T0)
    _assert_rejected(
        conn,
        "ck_activity_progress_completed_requires_end",
        lambda: _update_activity(conn, activity, state="completed"),
    )


def test_update_of_session_finished_before_lock_is_rejected(conn):
    participation = _insert_participation(conn)
    _assert_rejected(
        conn,
        "ck_participation_session_finished_not_before_locked",
        lambda: conn.execute(
            text("UPDATE participation SET session_finished_at = :t WHERE id = :id"),
            {"t": T0 - timedelta(milliseconds=1), "id": participation},
        ),
    )


# Uniqueness


def test_second_participation_for_the_same_participant_is_rejected(conn):
    participant_id = uuid.uuid4()
    _insert_participation(conn, participant_id=participant_id)
    _assert_rejected(
        conn,
        "uq_participation_participant_id",
        lambda: _insert_participation(conn, participant_id=participant_id),
    )


@pytest.mark.parametrize(
    ("constraint", "same"),
    [
        ("uq_activity_progress_participation_activity", "activity_id"),
        ("uq_activity_progress_participation_position", "position"),
    ],
)
def test_duplicate_activity_or_position_in_one_participation_is_rejected(conn, constraint, same):
    participation = _insert_participation(conn)
    first = {"activity_id": uuid.uuid4(), "position": 1}
    _insert_activity(conn, participation, **first)
    second = {"activity_id": uuid.uuid4(), "position": 2, same: first[same]}
    _assert_rejected(conn, constraint, lambda: _insert_activity(conn, participation, **second))


def test_second_submission_for_the_same_participant_and_activity_is_rejected(conn):
    participant_id = uuid.uuid4()
    activity_id = uuid.uuid4()
    participation = _insert_participation(conn, participant_id=participant_id)
    first_row = _insert_activity(conn, participation, activity_id=activity_id, **_completed())
    _insert_submission(conn, first_row, participant_id, activity_id)

    # A second activity row carrying the same pair isolates the pair constraint from the
    # one-submission-per-row constraint.
    other_participation = _insert_participation(conn)
    other_row = _insert_activity(conn, other_participation, **_completed())
    _assert_rejected(
        conn,
        "uq_submission_participant_activity",
        lambda: _insert_submission(conn, other_row, participant_id, activity_id),
    )


def test_second_submission_for_the_same_activity_row_is_rejected(conn):
    participant_id = uuid.uuid4()
    participation = _insert_participation(conn, participant_id=participant_id)
    activity_id = uuid.uuid4()
    row = _insert_activity(conn, participation, activity_id=activity_id, **_completed())
    _insert_submission(conn, row, participant_id, activity_id)
    _assert_rejected(
        conn,
        "uq_submission_activity_progress_id",
        lambda: _insert_submission(conn, row, uuid.uuid4(), uuid.uuid4()),
    )


# Single in-progress activity per participation


def _in_progress(**overrides) -> dict:
    return {"state": "in_progress", "started_at": T0} | overrides


def test_second_in_progress_insert_in_one_participation_is_rejected(conn):
    participation = _insert_participation(conn)
    _insert_activity(conn, participation, position=1, **_in_progress())
    _assert_rejected(
        conn,
        SINGLE_IN_PROGRESS_INDEX,
        lambda: _insert_activity(conn, participation, position=2, **_in_progress()),
    )


def test_update_of_second_activity_to_in_progress_is_rejected(conn):
    participation = _insert_participation(conn)
    _insert_activity(conn, participation, position=1, **_in_progress())
    waiting = _insert_activity(conn, participation, position=2)
    _assert_rejected(
        conn,
        SINGLE_IN_PROGRESS_INDEX,
        lambda: _update_activity(conn, waiting, **_in_progress()),
    )


def test_different_participants_may_each_have_an_in_progress_activity(conn):
    first = _insert_participation(conn)
    second = _insert_participation(conn)
    _insert_activity(conn, first, position=1, **_in_progress())
    _insert_activity(conn, second, position=1, **_in_progress())

    count = conn.execute(
        text("SELECT count(*) FROM activity_progress WHERE state = 'in_progress'")
    ).scalar_one()
    assert count == 2


def test_next_activity_may_start_after_the_previous_one_leaves_in_progress(conn):
    participation = _insert_participation(conn)
    first = _insert_activity(conn, participation, position=1, **_in_progress())
    second = _insert_activity(conn, participation, position=2)
    _insert_activity(conn, participation, position=3)

    # The index constrains only in_progress rows, so several rows in other states coexist.
    _update_activity(conn, first, **_completed())
    _update_activity(conn, second, **_in_progress())

    states = conn.execute(
        text("SELECT state FROM activity_progress WHERE participation_id = :p ORDER BY position"),
        {"p": participation},
    ).scalars()
    assert list(states) == ["completed", "in_progress", "not_started"]


def _index_names(conn) -> set[str]:
    return set(
        conn.execute(
            text("SELECT indexname FROM pg_indexes WHERE tablename = 'activity_progress'")
        ).scalars()
    )


def test_downgrade_removes_the_single_in_progress_index_and_upgrade_restores_it(conn):
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = conn
    assert SINGLE_IN_PROGRESS_INDEX in _index_names(conn)

    command.downgrade(cfg, "0002")
    assert SINGLE_IN_PROGRESS_INDEX not in _index_names(conn)
    participation = _insert_participation(conn)
    _insert_activity(conn, participation, position=1, **_in_progress())
    _insert_activity(conn, participation, position=2, **_in_progress())

    # The rows that violate the index are removed before upgrading again.
    conn.execute(
        text("DELETE FROM activity_progress WHERE participation_id = :p"), {"p": participation}
    )
    command.upgrade(cfg, "head")
    assert SINGLE_IN_PROGRESS_INDEX in _index_names(conn)
