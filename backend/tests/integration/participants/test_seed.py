"""Minimum V1 participant seed against the real Experiments service (S02-B09.min, task 9.1)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core import seeding
from app.core.clock import SystemClock
from app.db_models import Base
from app.modules.experiments import seed as experiments_seed
from app.modules.experiments import seed_full as full_seed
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


def _full_roster(session: Session):
    return {
        row.code: row for row in service.list_roster(session, full_seed.SEED_FULL_EXPERIMENT_ID)
    }


def _full_experiment_state(session: Session):
    session.expire_all()
    return session.execute(
        select(Experiment.revision, Experiment.updated_at, Experiment.frozen_at).where(
            Experiment.id == full_seed.SEED_FULL_EXPERIMENT_ID
        )
    ).one()


def test_the_full_set_has_the_four_states_on_the_full_experiment_only(session):
    assert participants_seed.SEED_FULL_EXPERIMENT_ID == full_seed.SEED_FULL_EXPERIMENT_ID
    _seed(session, "full")
    roster = _full_roster(session)
    assert sorted(roster) == ["200001", "200002", "200003", "200004"]
    assert [roster[c].status for c in sorted(roster)] == [
        "unassigned",
        "assigned",
        "assigned",
        "locked",
    ]
    assert roster["200002"].assigned_path_id != roster["200003"].assigned_path_id
    assert roster["200004"].assigned_path_id == roster["200002"].assigned_path_id
    assert session.scalar(select(func.count()).select_from(Participant)) == 4


def test_the_full_set_assigns_only_after_its_experiment_is_complete(session):
    # The Experiments seed ran first and left a complete, still unfrozen experiment.
    seeding._registry["experiments"](session, "full")
    session.commit()
    assert _full_experiment_state(session).frozen_at is None
    _seed(session, "full")
    assert _full_experiment_state(session).frozen_at is not None


def test_running_the_full_profile_twice_changes_nothing(session):
    _seed(session, "full")
    first = _rows(session)
    state = _full_experiment_state(session)
    _seed(session, "full")
    assert _rows(session) == first
    assert _full_experiment_state(session) == state
    assert len(first) == 4


def test_a_full_rerun_never_overwrites_a_later_assignment(session):
    _seed(session, "full")
    roster = _full_roster(session)
    service.unassign_path(session, SystemClock(), roster["200002"].participant_id)
    changed = _rows(session)
    _seed(session, "full")
    assert _rows(session) == changed


def test_the_profiles_do_not_change_each_other(session):
    _seed(session, "minimum")
    minimum_rows = _rows(session)
    minimum_state = session.execute(
        select(Experiment.revision, Experiment.updated_at, Experiment.frozen_at).where(
            Experiment.id == experiments_seed.SEED_EXPERIMENT_ID
        )
    ).one()
    _seed(session, "full")
    session.expire_all()
    assert [r for r in _rows(session) if r[0].startswith("1")] == minimum_rows
    assert (
        session.execute(
            select(Experiment.revision, Experiment.updated_at, Experiment.frozen_at).where(
                Experiment.id == experiments_seed.SEED_EXPERIMENT_ID
            )
        ).one()
        == minimum_state
    )
    assert sorted(r[0] for r in _rows(session)) == [
        "100001",
        "100002",
        "100003",
        "100004",
        "200001",
        "200002",
        "200003",
        "200004",
    ]
    # Rerunning both, in the other order, still leaves one set per profile.
    _seed(session, "full")
    _seed(session, "minimum")
    assert len(_rows(session)) == 8
