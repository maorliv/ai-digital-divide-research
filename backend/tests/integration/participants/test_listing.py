"""`list_participants` for Monitoring (P13; criteria 13.1, 13.3 to 13.6, 13.10 to 13.12)."""

import re
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text

from app.modules.experiments.errors import ExperimentBusy, ExperimentNotFound
from app.modules.participants import service
from app.modules.participants.experiments_seam import get_experiments_service
from app.modules.participants.schemas import ParticipantListItem
from tests.fakes.experiments_service import FakeExperimentsService, FakePreview

CONTRACT = Path(__file__).parents[4] / "contracts" / "participant-entry-and-assignment.md"
T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _list(new_session, experiment_id, experiments=None):
    # The seeded experiment has no conditions, so the real preview would call it invalid. The
    # existence check is stood in for by a fake that answers like a known experiment.
    if experiments is None:
        experiments = FakeExperimentsService(FakePreview(experiment_id, False, "c", []))
    with new_session() as session:
        return service.list_participants(session, experiment_id, experiments=experiments)


def test_an_experiment_with_no_participants_returns_an_empty_list(db, new_session):
    seed = db.experiment()
    assert _list(new_session, seed.experiment_id) == []


def test_the_real_preview_tells_an_unknown_experiment_from_a_known_one(db, new_session):
    with pytest.raises(ExperimentNotFound):
        _list(new_session, uuid.uuid4(), get_experiments_service())


def test_unknown_experiment_raises_and_differs_from_empty(db, new_session):
    fake = FakeExperimentsService(raises=ExperimentNotFound())
    with pytest.raises(ExperimentNotFound):
        _list(new_session, uuid.uuid4(), fake)
    assert fake.preview_calls == 1


def test_a_busy_preview_propagates_and_is_never_an_empty_list(db, new_session):
    seed = db.experiment()
    with pytest.raises(ExperimentBusy):
        _list(new_session, seed.experiment_id, FakeExperimentsService(raises=ExperimentBusy()))


def test_order_is_creation_time_then_id_and_stable(db, new_session):
    seed = db.experiment()
    other = db.experiment()
    db.participant(other.experiment_id, other.path_ids[0])
    created = [db.participant(seed.experiment_id) for _ in range(4)]
    ties = sorted(created[:2])
    with db.engine.begin() as conn:
        # Two share a creation time, so the identifier breaks the tie.
        offsets = [(created[3], 2), (created[2], 1), (ties[0], 0), (ties[1], 0)]
        for participant_id, hours_before in offsets:
            conn.execute(
                text("UPDATE participants SET created_at = :t WHERE id = :i"),
                {"t": T0 - timedelta(hours=hours_before), "i": participant_id},
            )
    first = _list(new_session, seed.experiment_id)
    assert [item.participant_id for item in first] == [created[3], created[2], *ties]
    assert _list(new_session, seed.experiment_id) == first


def test_path_and_reference_are_present_together_or_absent_together(db, new_session):
    seed = db.experiment()
    unassigned = db.participant(seed.experiment_id)
    assigned = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)
    items = {i.participant_id: i for i in _list(new_session, seed.experiment_id)}
    assert items[unassigned].assigned_path_id is None and items[unassigned].definition_ref is None
    row = db.participant_row(assigned)
    assert items[assigned].assigned_path_id == seed.path_ids[0]
    assert items[assigned].definition_ref == row.definition_ref
    assert items[assigned].participant_code == row.code
    for item in items.values():
        assert (item.assigned_path_id is None) == (item.definition_ref is None)


def test_the_listing_is_identical_for_locked_and_unlocked_participants(db, new_session):
    seed = db.experiment()
    free = db.participant(seed.experiment_id, seed.path_ids[0])
    locked = db.participant(seed.experiment_id, seed.path_ids[0], locked=True)
    items = {i.participant_id: i for i in _list(new_session, seed.experiment_id)}
    assert type(items[free]) is type(items[locked]) is ParticipantListItem
    assert set(items[free].model_dump()) == set(items[locked].model_dump())


def test_the_item_has_no_lock_status_or_cancellation_field():
    assert set(ParticipantListItem.model_fields) == {
        "participant_id",
        "participant_code",
        "assigned_path_id",
        "definition_ref",
    }


def test_the_listing_writes_nothing(db, new_session):
    seed = db.experiment()
    participant = db.participant(seed.experiment_id, seed.path_ids[0])
    before = db.participant_row(participant)
    _list(new_session, seed.experiment_id)
    assert db.participant_row(participant) == before


def test_only_monitoring_may_call_the_listing_and_it_may_call_nothing_else():
    rows = {}
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\|\s*`(\w+)`\s*\|[^|]*\|([^|]*)\|", line)
        if match:
            rows[match.group(1)] = match.group(2)
    assert "monitoring" in rows["list_participants"]
    for operation in ("resolve_entry", "identify_participant", "get_assignment", "lock_assignment"):
        assert "monitoring" not in rows[operation], operation
