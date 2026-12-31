"""`list_interactions` for `monitoring` on PostgreSQL (Spec 04, task 4.2; design Interface provided
to monitoring, I-10).

Order by activity then sequence, filter by activity, empty for unknown ids, `InteractionStoreError`
on a forced failure, DTOs only, content exactly as persisted, and row counts unchanged.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.ids import EntityId
from app.modules.ai_interaction.errors import InteractionStoreError
from app.modules.ai_interaction.models import InteractionRecord
from app.modules.ai_interaction.repository import InteractionRepository, TurnKey
from app.modules.ai_interaction.schemas import InteractionRecordDto
from app.modules.ai_interaction.service import build_turn, list_interactions
from tests.integration.ai_interaction.conftest import stored_rows

FIELDS = {
    "interaction_id",
    "participant_id",
    "activity_id",
    "sequence",
    "sender",
    "content",
    "created_at",
}
T0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def _record_turns(session, participant_id: EntityId, activity_id: EntityId, *prompts: str) -> None:
    repository = InteractionRepository(session)
    for index, prompt in enumerate(prompts):
        received = T0 + timedelta(minutes=index)
        turn = build_turn(
            2 * index + 1, prompt, f"reply to {prompt}", received, received + timedelta(seconds=2)
        )
        repository.insert_turn(TurnKey(participant_id, activity_id, uuid.uuid4()), turn)
    session.commit()


def _row_count(connection) -> int:
    return connection.execute(text("SELECT count(*) FROM interaction_record")).scalar_one()


@pytest.fixture
def recorded(chat_session):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    first, second, bobs = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    _record_turns(chat_session, alice, second, "  שאלה עם רווחים \n", "שאלה שנייה")
    _record_turns(chat_session, alice, first, "first activity")
    _record_turns(chat_session, bob, bobs, "bob's prompt")
    return {"alice": alice, "bob": bob, "first": first, "second": second, "bobs": bobs}


def test_records_are_ordered_by_activity_then_sequence_and_match_the_stored_rows(
    chat_session, migrated_connection, recorded
):
    alice = recorded["alice"]

    records = list_interactions(chat_session, alice)

    rows = [r for r in stored_rows(migrated_connection) if r["participant_id"] == alice]
    assert [(r.activity_id, r.sequence) for r in records] == sorted(
        (r["activity_id"], r["sequence"]) for r in rows
    )
    assert {r.activity_id for r in records} == {recorded["first"], recorded["second"]}
    by_id = {row["interaction_id"]: row for row in rows}
    assert len(records) == len(rows) == 6
    for record in records:
        row = by_id[record.interaction_id]
        # Exactly as persisted, including surrounding whitespace.
        assert record.model_dump() == {field: row[field] for field in FIELDS}
    assert "  שאלה עם רווחים \n" in [r.content for r in records]


def test_an_activity_id_filters_to_that_conversation(chat_session, recorded):
    records = list_interactions(chat_session, recorded["alice"], recorded["second"])

    assert [(r.sequence, r.sender) for r in records] == [
        (1, "participant"),
        (2, "assistant"),
        (3, "participant"),
        (4, "assistant"),
    ]
    assert {(r.participant_id, r.activity_id) for r in records} == {
        (recorded["alice"], recorded["second"])
    }


def test_another_participants_activity_returns_nothing(chat_session, recorded):
    assert list_interactions(chat_session, recorded["alice"], recorded["bobs"]) == []
    assert [r.content for r in list_interactions(chat_session, recorded["bob"])] == [
        "bob's prompt",
        "reply to bob's prompt",
    ]


@pytest.mark.parametrize("unknown", ["participant", "activity"])
def test_unknown_ids_return_an_empty_list(chat_session, recorded, unknown):
    if unknown == "participant":
        assert list_interactions(chat_session, uuid.uuid4()) == []
    else:
        assert list_interactions(chat_session, recorded["alice"], uuid.uuid4()) == []


def test_a_participant_with_no_messages_returns_an_empty_list(chat_session):
    assert list_interactions(chat_session, uuid.uuid4()) == []


def test_only_dtos_are_returned(chat_session, recorded):
    records = list_interactions(chat_session, recorded["alice"])

    assert records
    for record in records:
        assert type(record) is InteractionRecordDto
        assert not isinstance(record, InteractionRecord)
        assert set(record.model_dump()) == FIELDS


def test_reading_changes_no_data(chat_session, migrated_connection, recorded):
    rows = stored_rows(migrated_connection)
    count = _row_count(migrated_connection)

    for _ in range(3):
        list_interactions(chat_session, recorded["alice"])
        list_interactions(chat_session, recorded["bob"], recorded["bobs"])
        list_interactions(chat_session, uuid.uuid4())

    assert _row_count(migrated_connection) == count
    assert stored_rows(migrated_connection) == rows
    assert not chat_session.new and not chat_session.dirty and not chat_session.deleted


def test_a_failed_read_raises_interaction_store_error_and_never_an_empty_list(
    chat_session, recorded
):
    # A real PostgreSQL failure: the transaction is aborted, so the next read fails.
    with pytest.raises(DBAPIError):
        chat_session.execute(text("SELECT 1 / 0"))

    with pytest.raises(InteractionStoreError) as raised:
        list_interactions(chat_session, recorded["alice"])

    assert raised.value.__cause__ is not None
    chat_session.rollback()
    assert len(list_interactions(chat_session, recorded["alice"])) == 6
