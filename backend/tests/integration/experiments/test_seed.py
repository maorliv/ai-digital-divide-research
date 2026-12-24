import uuid

from sqlalchemy import delete, func, select, text

from app.core import seeding
from app.core.clock import SystemClock
from app.db_models import Base
from app.modules.experiments import authoring, service
from app.modules.experiments.models import Experiment
from app.modules.experiments.seed import (
    SEED_EXPERIMENT_ID,
    SEED_EXPERIMENT_NAME,
    seed_experiments,
)
from tests.integration.experiments.test_get_execution_path import _freeze


def _snapshot(session):
    return session.execute(
        text(
            "SELECT e.id, e.revision, p.id AS path_id, a.id AS activity_id, a.position "
            "FROM experiments e JOIN execution_paths p ON p.experiment_id = e.id "
            "JOIN activities a ON a.path_id = p.id ORDER BY p.name_key, a.position"
        )
    ).all()


def test_seed_twice_leaves_one_valid_experiment_with_the_same_identifiers(schema_session):
    seeding.run_seed(schema_session, "minimum")
    first = _snapshot(schema_session)
    seeding.run_seed(schema_session, "minimum")
    assert _snapshot(schema_session) == first
    count = schema_session.scalar(
        select(func.count()).select_from(Experiment).where(Experiment.name == SEED_EXPERIMENT_NAME)
    )
    assert count == 1
    assert len({row.path_id for row in first}) == 2
    assert {row.revision for row in first} == {first[0].revision}


def _all_ids(session):
    """Every identifier the seed creates, per table."""
    return {
        table: set(session.scalars(text(f"SELECT id FROM {table}")))
        for table in (
            "experiments",
            "conditions",
            "tasks",
            "task_variants",
            "execution_paths",
            "activities",
        )
    }


def test_identifiers_are_fixed_across_a_reset_and_reseed(schema_session):
    seeding.run_seed(schema_session, "minimum")
    first_ids, first_rows = _all_ids(schema_session), _snapshot(schema_session)
    # The same deletion as `run_reset`, whose target check does not apply to this session.
    for table in reversed(Base.metadata.sorted_tables):
        schema_session.execute(delete(table))
    schema_session.expunge_all()
    assert not any(_all_ids(schema_session).values())

    seeding.run_seed(schema_session, "minimum")
    assert _all_ids(schema_session) == first_ids
    assert _snapshot(schema_session) == first_rows
    assert {name: len(ids) for name, ids in first_ids.items()} == {
        "experiments": 1,
        "conditions": 2,
        "tasks": 1,
        "task_variants": 2,
        "execution_paths": 2,
        "activities": 4,
    }


def test_the_reserved_identifier_never_changes():
    # Literal on purpose: a changed namespace or label must fail here.
    assert str(SEED_EXPERIMENT_ID) == "12c07482-e6ea-57e4-b138-f9023df2b994"


def test_a_researcher_experiment_with_the_same_name_is_not_taken_for_the_seed(schema_session):
    other = authoring.create_experiment(schema_session, SEED_EXPERIMENT_NAME, SystemClock())
    other_id = other.id
    assert other_id != SEED_EXPERIMENT_ID
    seeding.run_seed(schema_session, "minimum")
    seeding.run_seed(schema_session, "minimum")
    assert set(schema_session.scalars(select(Experiment.id))) == {other_id, SEED_EXPERIMENT_ID}
    preview = service.get_assignment_preview(schema_session, SEED_EXPERIMENT_ID)
    assert len(preview.paths) == 2
    assert service.get_assignment_preview(schema_session, other_id).paths == []


def test_every_seeded_path_is_assignable_and_uses_both_conditions(schema_session):
    seed_experiments(schema_session, "minimum")
    experiment_id = schema_session.scalar(select(Experiment.id))
    preview = service.get_assignment_preview(schema_session, experiment_id)
    assert not preview.frozen
    assert len(preview.paths) == 2
    assert all(p.assignable and not p.issues for p in preview.paths)
    flags = []
    ref = _freeze(schema_session, str(experiment_id))
    for p in preview.paths:
        path = service.get_execution_path(schema_session, p.path_id, ref)
        flags.append([a.ai_access_allowed for a in path.activities])
    assert flags == [[False, True], [True, False]]
    assert uuid.UUID(str(experiment_id))


def test_reads_checks_and_previews_leave_revision_and_updated_at_unchanged(schema_session):
    seed_experiments(schema_session, "minimum")
    experiment_id = schema_session.scalar(select(Experiment.id))
    preview = service.get_assignment_preview(schema_session, experiment_id)
    path_id = preview.paths[0].path_id
    ref = _freeze(schema_session, str(experiment_id))
    read = text("SELECT revision, updated_at FROM experiments WHERE id = :i")
    before = schema_session.execute(read, {"i": experiment_id}).one()
    service.get_assignment_preview(schema_session, experiment_id)
    service.check_path_assignable(schema_session, path_id)
    path = service.get_execution_path(schema_session, path_id, ref)
    service.get_task_variant_content(schema_session, path.activities[0].task_variant_id, ref)
    service.get_definition_labels(
        schema_session, experiment_ids=[experiment_id], definition_ref=ref
    )
    assert schema_session.execute(read, {"i": experiment_id}).one() == before
