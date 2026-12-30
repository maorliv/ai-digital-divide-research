"""Full V1 seed profile of the experiments module (Task 9.4).

A second experiment beside the Minimum one, with its own reserved identifiers: one `plain_text`
task and one `mobile_plan` task, two variants each, in two counterbalanced paths. It is created
complete through the normal authoring functions before anything is assigned to it, and the
frozen Minimum experiment is never read for editing or changed. The experiment is found again by
its reserved identifier, so a rerun, in any order with the Minimum profile and also after
participants were assigned to the Minimum experiment, changes nothing.

Every company, plan, offer and country below is invented and matches no real provider.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import SystemClock
from app.core.ids import EntityId
from app.modules.experiments import authoring
from app.modules.experiments.authoring import IdFactory
from app.modules.experiments.models import Condition, Experiment
from app.modules.experiments.schemas import ActivityIn, PathSave, TaskCreate, VariantCreate
from app.modules.experiments.task_types import (
    MobilePlanContent,
    MobilePlanOffer,
    MobilePlanTabs,
    PlainTextContent,
)

SEED_FULL_EXPERIMENT_NAME = "ניסוי דמה - פרופיל מלא"
SEED_FULL_PLAIN_TASK_NAME = "משימת כתיבה לדוגמה"
SEED_FULL_PLAN_TASK_NAME = "משימת בחירת חבילה לדוגמה"
SEED_FULL_PATH_NAMES = ("מסלול א", "מסלול ב")

# Reserved for the Full profile. Changing it changes every seeded identifier.
_NAMESPACE = uuid.UUID("a3c1d9e2-7b44-4f0a-8d15-2e6b9c0f4a71")


def _fixed_ids(label: str) -> IdFactory:
    """The 1st, 2nd, ... identifier of `label`, the same on every run and database."""
    count = 0

    def make_id() -> EntityId:
        nonlocal count
        count += 1
        return uuid.uuid5(_NAMESPACE, f"full:{label}:{count}")

    return make_id


SEED_FULL_EXPERIMENT_ID: EntityId = _fixed_ids("experiment")()

PLAIN_VARIANTS = (
    ("גרסה א", "כתבו הודעה קצרה לחבר שמזמין אתכם לפגישה. התוכן בדוי.", "חומר מקור בדוי א."),
    ("גרסה ב", "כתבו סיכום קצר של טקסט בדוי שמופיע בחומר המקור.", "חומר מקור בדוי ב."),
)

PLAN_INSTRUCTIONS = "עיינו בשתי ההצעות ובחרו את החבילה המתאימה ביותר לתרחיש."


def _offer(
    company: str,
    plan_name: str,
    price: str,
    data: str,
    marketing: str,
    details: str,
    browsing: str,
    clarifications: str,
    countries: list[str],
) -> MobilePlanOffer:
    return MobilePlanOffer(
        company=company,
        plan_name=plan_name,
        advertised_price=price,
        data_allowance=data,
        marketing_text=marketing,
        tabs=MobilePlanTabs(
            plan_details=details,
            domestic_browsing=browsing,
            clarifications=clarifications,
            countries=countries,
        ),
    )


PLAN_VARIANTS = (
    (
        "גרסה א",
        "אתם גולשים הרבה בנייד, מטיילים לעיתים בחו״ל ומחפשים חבילה במחיר סביר.",
        MobilePlanContent(
            offers=[
                _offer(
                    "תקשורת נחל דמיוני",
                    "חבילת מסלול כחול",
                    "39 ש״ח לחודש",
                    "100 ג׳יגה",
                    "גלישה נדיבה במחיר קבוע.",
                    "שיחות והודעות ללא הגבלה. 100 ג׳יגה בחודש.",
                    "גלישה מלאה בארץ.",
                    "המחיר מתייחס לשלושת החודשים הראשונים.",
                    ["נברלנד", "אטלנטיס"],
                ),
                _offer(
                    "סלולר כוכב בדוי",
                    "חבילת זהב לדוגמה",
                    "45 ש״ח לחודש",
                    "200 ג׳יגה",
                    "",
                    "שיחות והודעות ללא הגבלה. 200 ג׳יגה בחודש.",
                    "",
                    "",
                    [],
                ),
            ]
        ),
    ),
    (
        "גרסה ב",
        "אתם משתמשים בנייד בעיקר לשיחות והודעות ורוצים לשלם כמה שפחות.",
        MobilePlanContent(
            offers=[
                _offer(
                    "רשת אורן דמיונית",
                    "חבילה בסיסית לדוגמה",
                    "25 ש״ח לחודש",
                    "20 ג׳יגה",
                    "פשוט וזול.",
                    "שיחות והודעות ללא הגבלה. 20 ג׳יגה בחודש.",
                    "",
                    "אין התחייבות.",
                    ["נרניה"],
                ),
                _offer(
                    "קווי ים בדויים",
                    "חבילה משפחתית לדוגמה",
                    "55 ש״ח לחודש",
                    "300 ג׳יגה",
                    "",
                    "שיחות והודעות ללא הגבלה. 300 ג׳יגה בחודש.",
                    "גלישה מלאה בארץ.",
                    "",
                    [],
                ),
            ]
        ),
    ),
)


def seed_full_experiment(db: Session) -> None:
    """Create the Full experiment once; a second run finds it by its reserved identifier."""
    if db.scalar(select(Experiment.id).where(Experiment.id == SEED_FULL_EXPERIMENT_ID)):
        return
    clock = SystemClock()
    experiment = authoring.create_experiment(
        db, SEED_FULL_EXPERIMENT_NAME, clock, _fixed_ids("experiment")
    )
    task_id = _fixed_ids("task")
    plain_task = authoring.create_task(
        db,
        experiment.id,
        TaskCreate(name=SEED_FULL_PLAIN_TASK_NAME, task_type="plain_text"),
        clock,
        task_id,
    )
    plan_task = authoring.create_task(
        db,
        experiment.id,
        TaskCreate(name=SEED_FULL_PLAN_TASK_NAME, task_type="mobile_plan"),
        clock,
        task_id,
    )
    variant_id = _fixed_ids("variant")
    plain_ids = [
        authoring.create_variant(
            db,
            plain_task.id,
            VariantCreate(
                name=name,
                instructions=instructions,
                content=PlainTextContent(source_materials=source),
            ),
            clock,
            variant_id,
        ).id
        for name, instructions, source in PLAIN_VARIANTS
    ]
    plan_ids = [
        authoring.create_variant(
            db,
            plan_task.id,
            VariantCreate(
                name=name, instructions=PLAN_INSTRUCTIONS, scenario=scenario, content=content
            ),
            clock,
            variant_id,
        ).id
        for name, scenario, content in PLAN_VARIANTS
    ]
    conditions: dict[str, EntityId] = {
        key: condition_id
        for key, condition_id in db.execute(
            select(Condition.key, Condition.id).where(Condition.experiment_id == experiment.id)
        )
    }
    # Counterbalanced: each variant appears once with AI access and once without, over the paths.
    orders = (
        (
            (plain_ids[0], "no_ai"),
            (plain_ids[1], "ai"),
            (plan_ids[0], "no_ai"),
            (plan_ids[1], "ai"),
        ),
        (
            (plain_ids[0], "ai"),
            (plain_ids[1], "no_ai"),
            (plan_ids[0], "ai"),
            (plan_ids[1], "no_ai"),
        ),
    )
    path_id = _fixed_ids("path")
    activity_id = _fixed_ids("activity")
    for path_name, order in zip(SEED_FULL_PATH_NAMES, orders, strict=True):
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
