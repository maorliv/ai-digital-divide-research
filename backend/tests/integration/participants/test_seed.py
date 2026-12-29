"""Minimum V1 participant seed against the real Experiments service (S02-B09.min, task 9.1)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core import seeding
from app.db_models import Base
from app.modules.experiments import seed as experiments_seed
from app.modules.experiments.models import Experiment
from app.modules.participants import seed as participants_seed
from app.modules.participants import service
from app.modules.participants.models import Participant


@pytest.fixture
def session(committed_engine) -> Iterator[Session]:
    with Session(bind=committed_engine, expire_on_commit=False) as session:
        _empty(session)
        yield session
        session.rollback()
        _empty(session)


def _empty(session: Session) -> None:
    # The same deletion as `run_reset`, whose target check does not apply to this database.
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(delete(table))
    session.commit()


def _seed(session: Session, profile="minimum") -> None:
    seeding.run_seed(session, profile)
    session.commit()


def _rows(session: Session) -> list[tuple]:
    session.expire_all()
    return [
        (p.code, p.id, p.creation_request_id, p.assigned_path_id, p.assigned_at, p.locked_at)
        for p in session.scalars(select(Participant).order_by(Participant.code))
    ]


def test_the_module_registers_after_experiments():
    assert participants_seed.SEED_EXPERIMENT_ID == experiments_seed.SEED_EXPERIMENT_ID
    assert seeding.MODULE_ORDER.index("experiments") < seeding.MODULE_ORDER.index("participants")
    assert seeding._registry["participants"] is participants_seed.seed_participants
    assert seeding._registry["experiments"] is experiments_seed.seed_experiments


def test_the_minimum_set_has_the_four_states_with_fixed_codes(session):
    _seed(session)
    roster = {
        row.code: row for row in service.list_roster(session, experiments_seed.SEED_EXPERIMENT_ID)
    }
    assert sorted(roster) == ["100001", "100002", "100003", "100004"]
    assert [roster[c].status for c in sorted(roster)] == [
        "unassigned",
        "assigned",
        "assigned",
        "locked",
    ]
    assert roster["100002"].assigned_path_id != roster["100003"].assigned_path_id
    assert roster["100004"].assigned_path_id == roster["100002"].assigned_path_id
    frozen = session.scalar(select(Experiment.frozen_at))
    assert frozen is not None


def test_running_twice_changes_nothing(session):
    _seed(session)
    first = _rows(session)
    _seed(session)
    assert _rows(session) == first
    assert len(first) == 4


def test_a_rerun_never_overwrites_a_later_assignment(session):
    _seed(session)
    roster = {r.code: r for r in service.list_roster(session, experiments_seed.SEED_EXPERIMENT_ID)}
    other_path = roster["100003"].assigned_path_id
    # A later step: the unassigned participant is assigned, and an assigned one is unassigned.
    from app.core.clock import SystemClock
    from app.modules.participants.experiments_seam import get_experiments_service

    experiments = get_experiments_service()
    service.assign_path(
        session, experiments, SystemClock(), roster["100001"].participant_id, other_path
    )
    service.unassign_path(session, SystemClock(), roster["100002"].participant_id)
    changed = _rows(session)
    _seed(session)
    assert _rows(session) == changed


def test_a_reset_and_reseed_gives_the_same_codes_and_states(session):
    _seed(session)
    first = [(c, a is None, lk is None) for c, _, _, _, a, lk in _rows(session)]
    _empty(session)
    assert session.scalar(select(func.count()).select_from(Participant)) == 0
    _seed(session)
    assert [(c, a is None, lk is None) for c, _, _, _, a, lk in _rows(session)] == first


def test_the_full_profile_adds_no_participants(session):
    _seed(session, "full")
    assert session.scalar(select(func.count()).select_from(Participant)) == 0
