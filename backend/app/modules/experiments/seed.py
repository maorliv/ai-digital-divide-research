"""First synthetic seed of the experiments module (Minimum V1 profile).

One experiment with one `plain_text` task, two fictional variants and two counterbalanced
paths, all created through the normal authoring functions. It is found again by its fixed
name, so a second run changes nothing. Assigning a participant freezes an experiment, so this
experiment is never extended afterwards. The Full V1 content is a separate profile (Task 9.4).
Fictional content only: no real company, offer or participant data.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import SystemClock
from app.core.ids import EntityId
from app.core.seeding import Profile, register_seeder
from app.modules.experiments import authoring
from app.modules.experiments.models import Condition, Experiment
from app.modules.experiments.schemas import ActivityIn, PathSave, TaskCreate, VariantCreate
from app.modules.experiments.task_types import PlainTextContent

SEED_EXPERIMENT_NAME = "ניסוי דמה - פרופיל מינימלי"
SEED_TASK_NAME = "משימת כתיבה לדוגמה"
SEED_VARIANTS = (
    ("גרסה א", "כתבו הודעה קצרה לחבר שמזמינה אותו לפגישה. התוכן בדוי.", "חומר מקור בדוי א."),
    ("גרסה ב", "כתבו סיכום קצר של טקסט בדוי שמופיע בחומר המקור.", "חומר מקור בדוי ב."),
)
SEED_PATH_NAMES = ("מסלול א", "מסלול ב")


def seed_experiments(db: Session, profile: Profile) -> None:
    """Create the seed experiment once; the Full profile adds nothing here yet."""
    if db.scalar(select(Experiment.id).where(Experiment.name == SEED_EXPERIMENT_NAME)):
        return
    clock = SystemClock()
    experiment = authoring.create_experiment(db, SEED_EXPERIMENT_NAME, clock)
    task = authoring.create_task(
        db, experiment.id, TaskCreate(name=SEED_TASK_NAME, task_type="plain_text"), clock
    )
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
    for path_name, order in zip(SEED_PATH_NAMES, orders, strict=True):
        path = authoring.create_path(db, experiment.id, path_name, clock)
        authoring.save_path(
            db,
            path.id,
            PathSave(
                name=path_name,
                activities=[
                    ActivityIn(task_variant_id=variant_id, condition_id=conditions[key])
                    for variant_id, key in order
                ],
            ),
            clock,
        )
    db.flush()


register_seeder("experiments", seed_experiments)
