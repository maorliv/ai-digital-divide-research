"""First synthetic seed of the experiments module (Minimum V1 profile).

One experiment with one `plain_text` task, two fictional variants and two counterbalanced
paths, all created through the normal authoring functions. Every identifier is fixed, so a
reset and reseed gives the same ones. The experiment is found again by its reserved identifier
and never by its name, which a researcher may also use, so a second run changes nothing.
Assigning a participant freezes an experiment, so this experiment is never extended afterwards.
The Full V1 content is a separate profile in `seed_full.py`, added beside this experiment.
Fictional content only: no real company, offer or participant data.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import SystemClock
from app.core.ids import EntityId
from app.core.seeding import Profile, register_seeder
from app.modules.experiments import authoring
from app.modules.experiments.authoring import IdFactory
from app.modules.experiments.models import Condition, Experiment
from app.modules.experiments.schemas import ActivityIn, PathSave, TaskCreate, VariantCreate
from app.modules.experiments.seed_full import seed_full_experiment
from app.modules.experiments.task_types import PlainTextContent

SEED_EXPERIMENT_NAME = "ניסוי דמה - פרופיל מינימלי"
SEED_TASK_NAME = "משימת כתיבה לדוגמה"
SEED_VARIANTS = (
    ("גרסה א", "כתבו הודעה קצרה לחבר שמזמינה אותו לפגישה. התוכן בדוי.", "חומר מקור בדוי א."),
    ("גרסה ב", "כתבו סיכום קצר של טקסט בדוי שמופיע בחומר המקור.", "חומר מקור בדוי ב."),
)
SEED_PATH_NAMES = ("מסלול א", "מסלול ב")

# Reserved for the Minimum profile. Changing it changes every seeded identifier.
_NAMESPACE = uuid.UUID("6f0f2b1e-5d0c-4c0e-9a53-3c1f6b7a2d10")


def _fixed_ids(label: str) -> IdFactory:
    """The 1st, 2nd, ... identifier of `label`, the same on every run and database."""
    count = 0

    def make_id() -> EntityId:
        nonlocal count
        count += 1
        return uuid.uuid5(_NAMESPACE, f"minimum:{label}:{count}")

    return make_id


SEED_EXPERIMENT_ID: EntityId = _fixed_ids("experiment")()


def seed_experiments(db: Session, profile: Profile) -> None:
    """Create the Minimum experiment once; the Full profile adds its own beside it."""
    _seed_minimum_experiment(db)
    if profile == "full":
        seed_full_experiment(db)


def _seed_minimum_experiment(db: Session) -> None:
    if db.scalar(select(Experiment.id).where(Experiment.id == SEED_EXPERIMENT_ID)):
        return
    clock = SystemClock()
    experiment = authoring.create_experiment(
        db, SEED_EXPERIMENT_NAME, clock, _fixed_ids("experiment")
    )
    task = authoring.create_task(
        db,
        experiment.id,
        TaskCreate(name=SEED_TASK_NAME, task_type="plain_text"),
        clock,
        _fixed_ids("task"),
    )
    variant_id = _fixed_ids("variant")
    variant_ids = [
        authoring.create_variant(
            db,
            task.id,
            VariantCreate(
                name=name,
                instructions=instructions,
                content=PlainTextContent(source_materials=source),
            ),
            clock,
            variant_id,
        ).id
        for name, instructions, source in SEED_VARIANTS
    ]
    conditions: dict[str, EntityId] = {
        key: condition_id
        for key, condition_id in db.execute(
            select(Condition.key, Condition.id).where(Condition.experiment_id == experiment.id)
        )
    }
    # Counterbalanced: each variant appears once with AI access and once without.
    orders = (
        ((variant_ids[0], "no_ai"), (variant_ids[1], "ai")),
        ((variant_ids[0], "ai"), (variant_ids[1], "no_ai")),
    )
    path_id = _fixed_ids("path")
    activity_id = _fixed_ids("activity")
    for path_name, order in zip(SEED_PATH_NAMES, orders, strict=True):
        path = authoring.create_path(db, experiment.id, path_name, clock, path_id)
        authoring.save_path(
            db,
            path.id,
            PathSave(
                name=path_name,
                activities=[
                    ActivityIn(task_variant_id=ordered_variant_id, condition_id=conditions[key])
                    for ordered_variant_id, key in order
                ],
            ),
            clock,
            activity_id,
        )
    db.flush()


register_seeder("experiments", seed_experiments)
