"""Task 9.4: the Full V1 seed profile beside the frozen Minimum experiment."""

import re
import uuid

import pytest
from sqlalchemy import text

import app.modules.participants.seed  # noqa: F401  (registers the participant seeder)
from app.core import seeding
from app.modules.experiments import service
from app.modules.experiments.seed import SEED_EXPERIMENT_ID
from app.modules.experiments.seed_full import SEED_FULL_EXPERIMENT_ID
from tests.integration.experiments.test_get_execution_path import _freeze

TABLES = ("experiments", "conditions", "tasks", "task_variants", "execution_paths", "activities")

# Real Israeli providers and brands; no seed text may contain one.
REAL_NAMES = (
    "partner",
    "cellcom",
    "pelephone",
    "hot mobile",
    "golan",
    "rami levy",
    "xphone",
    "we4g",
    "bezeq",
    "orange",
    "012",
    "019",
    "פרטנר",
    "סלקום",
    "פלאפון",
    "הוט מובייל",
    "גולן טלקום",
    "רמי לוי",
    "בזק",
    "אורנג׳",
)


def _seed(session, profile):
    """One CLI run: seed, then commit, as `python -m app.core.seeding seed` does."""
    seeding.run_seed(session, profile)
    session.commit()


def _ids(session):
    return {t: set(session.scalars(text(f"SELECT id FROM {t}"))) for t in TABLES}


def _experiment_state(session, experiment_id):
    return session.execute(
        text(
            "SELECT e.revision, e.updated_at, e.frozen_at, "
            "(SELECT md5(string_agg(v.id::text || v.instructions || coalesce(v.scenario, '') "
            "|| v.content::text, '|' ORDER BY v.id)) FROM task_variants v "
            " WHERE v.experiment_id = e.id) AS content "
            "FROM experiments e WHERE e.id = :i"
        ),
        {"i": experiment_id},
    ).one()


def test_both_profiles_twice_leave_two_experiments_with_the_same_identifiers(schema_session):
    _seed(schema_session, "minimum")
    _seed(schema_session, "full")
    first = _ids(schema_session)
    _seed(schema_session, "minimum")
    _seed(schema_session, "full")
    assert _ids(schema_session) == first
    assert first["experiments"] == {SEED_EXPERIMENT_ID, SEED_FULL_EXPERIMENT_ID}
    assert SEED_EXPERIMENT_ID != SEED_FULL_EXPERIMENT_ID


def test_the_full_profile_works_before_the_minimum_one(schema_session):
    _seed(schema_session, "full")
    _seed(schema_session, "minimum")
    first = _ids(schema_session)
    _seed(schema_session, "full")
    assert _ids(schema_session) == first
    assert len(first["experiments"]) == 2


def test_the_minimum_profile_alone_does_not_create_the_full_experiment(schema_session):
    _seed(schema_session, "minimum")
    assert _ids(schema_session)["experiments"] == {SEED_EXPERIMENT_ID}


def test_the_full_profile_never_touches_the_minimum_experiment_even_after_assignment(
    schema_session,
):
    _seed(schema_session, "minimum")  # also runs the participant seed
    frozen = schema_session.scalar(
        text("SELECT frozen_at FROM experiments WHERE id = :i"), {"i": SEED_EXPERIMENT_ID}
    )
    assert frozen is not None, "the participant seed must have assigned to the Minimum experiment"
    before = _experiment_state(schema_session, SEED_EXPERIMENT_ID)

    _seed(schema_session, "full")
    _seed(schema_session, "full")
    _seed(schema_session, "minimum")

    assert _experiment_state(schema_session, SEED_EXPERIMENT_ID) == before
    # The Full participant set assigns after the complete experiment exists, which freezes it.
    assert _experiment_state(schema_session, SEED_FULL_EXPERIMENT_ID).frozen_at is not None


def test_the_full_experiment_is_complete_and_assignable_before_its_first_assignment(
    schema_session,
):
    # Only the Experiments seed: the participant seed would assign and freeze the experiment.
    seeding._registry["experiments"](schema_session, "full")
    schema_session.commit()
    preview = service.get_assignment_preview(schema_session, SEED_FULL_EXPERIMENT_ID)
    assert not preview.frozen
    assert len(preview.paths) == 2
    assert all(p.assignable and not p.issues for p in preview.paths)

    counts = dict(
        schema_session.execute(
            text(
                "SELECT t.task_type, count(v.id) FROM tasks t "
                "JOIN task_variants v ON v.task_id = t.id "
                "WHERE t.experiment_id = :i GROUP BY t.task_type"
            ),
            {"i": SEED_FULL_EXPERIMENT_ID},
        ).all()
    )
    assert counts == {"plain_text": 2, "mobile_plan": 2}

    ref = _freeze(schema_session, str(SEED_FULL_EXPERIMENT_ID))
    flags = []
    for entry in preview.paths:
        path = service.get_execution_path(schema_session, entry.path_id, ref)
        assert len(path.activities) == 4
        flags.append([a.ai_access_allowed for a in path.activities])
        for activity in path.activities:
            content = service.get_task_variant_content(
                schema_session, activity.task_variant_id, ref
            )
            if content.content.task_type == "mobile_plan":
                assert len(content.content.offers) == 2
    assert flags == [[False, True, False, True], [True, False, True, False]]


def test_no_seed_text_matches_a_real_company(schema_session):
    _seed(schema_session, "full")
    rows = schema_session.execute(
        text(
            "SELECT v.name || ' ' || v.instructions || ' ' || coalesce(v.scenario, '') "
            "|| ' ' || v.content::text FROM task_variants v WHERE v.experiment_id = :i"
        ),
        {"i": SEED_FULL_EXPERIMENT_ID},
    ).scalars()
    seeded = " ".join(rows).lower()
    assert "דמיוני" in seeded  # guards against an empty query result
    for name in REAL_NAMES:
        pattern = rf"\b{re.escape(name)}\b" if name.isascii() else re.escape(name)
        assert not re.search(pattern, seeded), name


def test_the_reserved_full_identifier_never_changes():
    assert uuid.UUID(str(SEED_FULL_EXPERIMENT_ID)).version == 5
    # Literal on purpose: a changed namespace or label must fail here.
    assert str(SEED_FULL_EXPERIMENT_ID) == "9ac5dac2-d1c4-5c4a-b8d1-9bca95f199f6"


@pytest.mark.parametrize("profile", ["minimum", "full"])
def test_a_reseed_after_a_reset_gives_the_same_identifiers(schema_session, profile):
    from sqlalchemy import delete

    from app.db_models import Base

    _seed(schema_session, profile)
    first = _ids(schema_session)
    for table in reversed(Base.metadata.sorted_tables):
        schema_session.execute(delete(table))
    schema_session.expunge_all()
    _seed(schema_session, profile)
    assert _ids(schema_session) == first
