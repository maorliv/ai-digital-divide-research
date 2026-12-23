"""Researcher HTTP routes of the experiments module (sync endpoints).

Each mutating route commits explicitly, as the last step before it builds its response, so a
failed commit can never be reported as success. Any error rolls the whole request back.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends, status
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.core.database import get_session
from app.core.ids import EntityId
from app.core.routing import researcher_router
from app.modules.experiments import authoring, queries
from app.modules.experiments.schemas import (
    ExperimentCreate,
    ExperimentDetail,
    ExperimentRename,
    ExperimentSummary,
    PathCreate,
    PathOut,
    PathSave,
    TaskCreate,
    TaskOut,
    TaskUpdate,
    VariantCreate,
    VariantOut,
    VariantUpdate,
)

DbSession = Annotated[Session, Depends(get_session)]
ClockDep = Annotated[Clock, Depends(get_clock)]


@contextmanager
def _write_transaction(db: Session) -> Iterator[None]:
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


@researcher_router.get("/experiments", response_model=list[ExperimentSummary])
def list_experiments(db: DbSession) -> list[ExperimentSummary]:
    return queries.list_experiments(db)


@researcher_router.post(
    "/experiments", response_model=ExperimentSummary, status_code=status.HTTP_201_CREATED
)
def create_experiment(body: ExperimentCreate, db: DbSession, clock: ClockDep) -> ExperimentSummary:
    with _write_transaction(db):
        experiment = authoring.create_experiment(db, body.name, clock)
    return queries.experiment_summary(experiment)


@researcher_router.get("/experiments/{experiment_id}", response_model=ExperimentDetail)
def read_experiment(experiment_id: EntityId, db: DbSession) -> ExperimentDetail:
    return queries.read_experiment_detail(db, experiment_id)


@researcher_router.patch("/experiments/{experiment_id}", response_model=ExperimentSummary)
def rename_experiment(
    experiment_id: EntityId, body: ExperimentRename, db: DbSession, clock: ClockDep
) -> ExperimentSummary:
    with _write_transaction(db):
        experiment = authoring.rename_experiment(db, experiment_id, body.name, clock)
    return queries.experiment_summary(experiment)


@researcher_router.post(
    "/experiments/{experiment_id}/tasks",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    experiment_id: EntityId, body: TaskCreate, db: DbSession, clock: ClockDep
) -> TaskOut:
    with _write_transaction(db):
        task = authoring.create_task(db, experiment_id, body, clock)
    return queries.task_out(task)


@researcher_router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: EntityId, body: TaskUpdate, db: DbSession, clock: ClockDep) -> TaskOut:
    with _write_transaction(db):
        task = authoring.update_task(db, task_id, body, clock)
    return queries.task_out(task)


@researcher_router.post(
    "/tasks/{task_id}/variants", response_model=VariantOut, status_code=status.HTTP_201_CREATED
)
def create_variant(
    task_id: EntityId, body: VariantCreate, db: DbSession, clock: ClockDep
) -> VariantOut:
    with _write_transaction(db):
        variant = authoring.create_variant(db, task_id, body, clock)
    return queries.variant_response(db, variant)


@researcher_router.patch("/variants/{variant_id}", response_model=VariantOut)
def update_variant(
    variant_id: EntityId, body: VariantUpdate, db: DbSession, clock: ClockDep
) -> VariantOut:
    with _write_transaction(db):
        variant = authoring.update_variant(db, variant_id, body, clock)
    return queries.variant_response(db, variant)


@researcher_router.post(
    "/experiments/{experiment_id}/paths",
    response_model=PathOut,
    status_code=status.HTTP_201_CREATED,
)
def create_path(
    experiment_id: EntityId, body: PathCreate, db: DbSession, clock: ClockDep
) -> PathOut:
    with _write_transaction(db):
        path = authoring.create_path(db, experiment_id, body.name, clock)
    return path


@researcher_router.put("/paths/{path_id}", response_model=PathOut)
def save_path(path_id: EntityId, body: PathSave, db: DbSession, clock: ClockDep) -> PathOut:
    with _write_transaction(db):
        path = authoring.save_path(db, path_id, body, clock)
    return path
