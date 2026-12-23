"""Consistent definition reads on real PostgreSQL with separate sessions and no sleeps.

A connection-level statement listener on the reading session fires a writer, committed on
another session, just before a chosen statement, so every interleaving is deterministic.
"""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock
from app.modules.experiments import authoring, definition
from app.modules.experiments.errors import (
    ExperimentBusy,
    ExperimentNotFound,
    StoredDefinitionInvalid,
)
from app.modules.experiments.models import TaskVariant
from app.modules.experiments.path_rules import REFERENCE_INVALID, evaluate_path
from app.modules.experiments.schemas import (
    ActivityIn,
    PathSave,
    TaskCreate,
    VariantCreate,
    VariantUpdate,
)


@pytest.fixture
def factory(committed_engine) -> sessionmaker:
    return sessionmaker(bind=committed_engine, expire_on_commit=False)


@pytest.fixture
def seeded(factory, clock: FixedClock) -> dict:
    """A committed experiment with one task, one variant and one path with one activity."""
    with factory() as s:
        experiment = authoring.create_experiment(s, "ניסוי", clock)
        s.commit()
        task = authoring.create_task(s, experiment.id, TaskCreate(name="משימה"), clock)
        s.commit()
        variant = authoring.create_variant(s, task.id, VariantCreate(name="גרסה"), clock)
        s.commit()
        path = authoring.create_path(s, experiment.id, "מסלול", clock)
        s.commit()
        conditions = definition.read_definition(s, experiment.id).conditions
        ai = next(c for c in conditions if c.key == "ai")
        saved = authoring.save_path(
            s,
            path.id,
            PathSave(
                name="מסלול",
                activities=[ActivityIn(task_variant_id=variant.id, condition_id=ai.id)],
            ),
            clock,
        )
        s.commit()
        return {
            "experiment": experiment.id,
            "task": task.id,
            "variant": variant.id,
            "path": saved.id,
            "ai": ai.id,
        }


@dataclass
class Listener:
    """Counts the reader's statements and runs one writer before a chosen statement number."""

    actions: dict[int, Callable[[], None]] = field(default_factory=dict)
    count: int = 0

    def __call__(self, conn, cursor, statement, parameters, context, executemany) -> None:
        self.count += 1
        action = self.actions.pop(self.count, None)
        if action is not None:
            action()


@pytest.fixture
def reader(factory) -> Iterator[tuple[Session, Listener]]:
    with factory() as session:
        listener = Listener()
        connection = session.connection()
        event.listen(connection, "before_cursor_execute", listener)
        try:
            yield session, listener
        finally:
            event.remove(connection, "before_cursor_execute", listener)
            session.rollback()


def _write(factory, clock, fn: Callable[[Session], None]) -> Callable[[], None]:
    def run() -> None:
        with factory() as writer:
            fn(writer)
            writer.commit()

    return run


def test_variant_and_activity_committed_together_never_give_reference_invalid(
    reader, factory, seeded, clock
):
    session, listener = reader
    experiment_id = seeded["experiment"]

    def add_variant_and_use_it(w: Session) -> None:
        variant = authoring.create_variant(
            w, seeded["task"], VariantCreate(name="גרסה חדשה"), clock
        )
        authoring.save_path(
            w,
            seeded["path"],
            PathSave(
                name="מסלול",
                activities=[
                    ActivityIn(task_variant_id=variant.id, condition_id=seeded["ai"]),
                ],
            ),
            clock,
        )

    # Statement 6 is the activities load: the variants were read before the write.
    listener.actions[6] = _write(factory, clock, add_variant_and_use_it)
    snapshot = definition.read_definition(session, experiment_id)

    assert len(snapshot.variants) == 2
    rules = snapshot.rules_snapshot()
    for path in snapshot.paths:
        assert REFERENCE_INVALID not in {i.code for i in evaluate_path(rules, path.id)}
    assert listener.count == 14


def test_freeze_without_revision_change_forces_one_retry_with_unchanged_confirmation(
    reader, factory, seeded
):
    session, listener = reader
    experiment_id = seeded["experiment"]
    with factory() as other:
        before = definition.read_definition(other, experiment_id)

    def freeze() -> None:
        with factory() as w:
            w.execute(
                text("UPDATE experiments SET frozen_at = :t, definition_ref = :r WHERE id = :i"),
                {"t": datetime(2026, 1, 2, tzinfo=UTC), "r": uuid.uuid4(), "i": experiment_id},
            )
            w.commit()

    listener.actions[6] = freeze
    snapshot = definition.read_definition(session, experiment_id)

    assert listener.count == 14
    assert snapshot.frozen is True
    assert snapshot.revision == before.revision
    assert snapshot.confirmation == before.confirmation


def test_stale_identity_map_does_not_leak_into_a_read(reader, factory, seeded, clock):
    session, _ = reader
    stale = session.get(TaskVariant, seeded["variant"])
    assert stale is not None and stale.instructions == ""
    _write(
        factory,
        clock,
        lambda w: authoring.update_variant(
            w, seeded["variant"], VariantUpdate(instructions="חדש"), clock
        ),
    )()

    snapshot = definition.read_definition(session, seeded["experiment"])

    assert stale.instructions == ""
    assert [v.instructions for v in snapshot.variants] == ["חדש"]


def test_stale_identity_map_does_not_leak_into_a_retry(reader, factory, seeded, clock):
    session, listener = reader
    stale = session.get(TaskVariant, seeded["variant"])
    assert stale is not None
    listener.count = 0
    listener.actions[3] = _write(
        factory,
        clock,
        lambda w: authoring.update_variant(
            w, seeded["variant"], VariantUpdate(instructions="חדש"), clock
        ),
    )

    snapshot = definition.read_definition(session, seeded["experiment"])

    assert listener.count == 14
    assert [v.instructions for v in snapshot.variants] == ["חדש"]


def test_three_discarded_attempts_raise_busy_within_twenty_one_statements(
    reader, factory, seeded, clock
):
    session, listener = reader
    for n, statement in enumerate((6, 13, 20)):
        listener.actions[statement] = _write(
            factory,
            clock,
            lambda w, n=n: authoring.rename_experiment(w, seeded["experiment"], f"שם {n}", clock),
        )

    with pytest.raises(ExperimentBusy):
        definition.read_definition(session, seeded["experiment"])

    assert listener.count == 21


def test_rename_between_reads_is_never_mixed_with_old_content(reader, factory, seeded, clock):
    session, listener = reader
    listener.actions[2] = _write(
        factory,
        clock,
        lambda w: authoring.rename_experiment(w, seeded["experiment"], "שם חדש", clock),
    )

    snapshot = definition.read_definition(session, seeded["experiment"])

    assert snapshot.name == "שם חדש"
    assert listener.count == 14


@pytest.mark.parametrize("extra_paths", [0, 49])
def test_statement_count_is_seven_regardless_of_path_count(
    reader, factory, seeded, clock, extra_paths
):
    session, listener = reader
    with factory() as w:
        for i in range(extra_paths):
            authoring.create_path(w, seeded["experiment"], f"נתיב {i}", clock)
        w.commit()
    listener.count = 0

    snapshot = definition.read_definition(session, seeded["experiment"])

    assert len(snapshot.paths) == extra_paths + 1
    assert listener.count == 7


def test_equal_created_at_values_give_a_stable_order(reader, factory, seeded, clock):
    session, _ = reader
    with factory() as w:
        for i in range(4):
            task = authoring.create_task(
                w, seeded["experiment"], TaskCreate(name=f"משימה {i}"), clock
            )
            authoring.create_variant(w, task.id, VariantCreate(name="v"), clock)
            authoring.create_path(w, seeded["experiment"], f"נתיב {i}", clock)
        w.commit()

    first = definition.read_definition(session, seeded["experiment"])
    second = definition.read_definition(session, seeded["experiment"])

    for rows in (first.tasks, first.variants, first.paths):
        ids = [r.id for r in rows]
        assert ids == sorted(ids)
    assert first == second


def test_writer_started_during_a_locked_pass_waits(reader, factory, seeded, clock):
    session, listener = reader
    session.execute(
        text("SELECT 1 FROM experiments WHERE id = :i FOR UPDATE"), {"i": seeded["experiment"]}
    )
    outcome: list[type[BaseException]] = []

    def blocked_writer() -> None:
        with factory() as w:
            try:
                with authoring.editable_experiment(w, seeded["experiment"], clock):
                    pass
            except ExperimentBusy:
                outcome.append(ExperimentBusy)
            w.rollback()

    # The writer runs between two statements of the locked pass, with a short lock timeout.
    monkey_timeout = authoring.LOCK_TIMEOUT
    authoring.LOCK_TIMEOUT = "100ms"
    listener.count = 0
    listener.actions[3] = blocked_writer
    try:
        snapshot = definition.read_definition_locked(session, seeded["experiment"])
    finally:
        authoring.LOCK_TIMEOUT = monkey_timeout

    assert outcome == [ExperimentBusy]
    assert snapshot.revision >= 1
    assert listener.count == 6


def test_missing_experiment_raises_not_found_at_once(reader):
    session, listener = reader
    with pytest.raises(ExperimentNotFound):
        definition.read_definition(session, uuid.uuid4())
    assert listener.count == 1


def test_missing_condition_raises_stored_definition_invalid(reader, factory, seeded):
    session, _ = reader
    with factory() as w:
        w.execute(
            text("DELETE FROM conditions WHERE experiment_id = :i AND key = 'no_ai'"),
            {"i": seeded["experiment"]},
        )
        w.commit()
    with pytest.raises(StoredDefinitionInvalid):
        definition.read_definition(session, seeded["experiment"])


def test_task_and_variant_created_between_tasks_and_variants_queries_retry_cleanly(
    reader, factory, seeded, clock
):
    session, listener = reader

    def add_task_and_variant(w: Session) -> None:
        task = authoring.create_task(w, seeded["experiment"], TaskCreate(name="משימה ב"), clock)
        authoring.create_variant(w, task.id, VariantCreate(name="גרסה ב"), clock)

    # Statement 4 is the variants query: the tasks query ran before the write, so the new
    # variant is visible while its task is not.
    listener.actions[4] = _write(factory, clock, add_task_and_variant)
    snapshot = definition.read_definition(session, seeded["experiment"])

    assert listener.count == 14
    assert len(snapshot.tasks) == 2
    assert len(snapshot.variants) == 2
    task_ids = {t.id for t in snapshot.tasks}
    assert {v.task_id for v in snapshot.variants} <= task_ids
