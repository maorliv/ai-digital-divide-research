import uuid

from sqlalchemy import func, select, text

from app.core import seeding
from app.modules.experiments import service
from app.modules.experiments.models import Experiment
from app.modules.experiments.seed import SEED_EXPERIMENT_NAME, seed_experiments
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
