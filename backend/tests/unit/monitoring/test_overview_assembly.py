"""Overview load over provider fakes (Spec 05 task 4.1: IT-8, UT-9, MA-1, MA-2).
Fakes run under the `per_source` snapshot, so no database is needed. The same load runs against
the real providers in `tests/integration/monitoring/test_overview_endpoint.py`."""

import json
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest

from app.core.clock import FixedClock
from app.modules.monitoring import assembly
from app.modules.monitoring.assumptions import CURRENT, DRAFTED
from app.modules.monitoring.classification import ParticipationState as S
from app.modules.monitoring.errors import ExperimentNotFoundForMonitoring
from app.modules.monitoring.gateways import ProviderOp, Providers
from app.modules.monitoring.snapshot import read_snapshot

EXP, REF, PATH_A, PATH_B = (uuid.uuid4() for _ in range(4))
ACT = [uuid.uuid4(), uuid.uuid4()]
VARIANT, COND = uuid.uuid4(), uuid.uuid4()
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
SECRET_OUTPUT = "RAW-ANSWER-TEXT"
SECRET_PARTIAL = "PARTIAL-DRAFT-TEXT"


class ExperimentGone(Exception):
    pass


class ProgressMissing(Exception):
    pass


class Boom(Exception):
    pass


def _person(code, path=PATH_A):
    return NS(
        participant_id=uuid.uuid4(),
        participant_code=code,
        assigned_path_id=path,
        definition_ref=REF if path else None,
    )


def _activity(activity_id, state="completed", **over):
    values = dict(
        activity_id=activity_id, experiment_id=EXP, path_id=PATH_A, definition_ref=REF,
        task_variant_id=VARIANT, condition_id=COND, state=state, partial_output=SECRET_PARTIAL,
        started_at=NOW, ended_at=NOW, duration_ms=10,
    )  # fmt: skip
    return NS(**{**values, **over})


def _submission(person, activity_id, **over):
    values = dict(
        experiment_id=EXP, path_id=person.assigned_path_id, definition_ref=REF,
        task_variant_id=VARIANT, condition_id=COND, participant_id=person.participant_id,
        activity_id=activity_id, submission_id=uuid.uuid4(), raw_output=SECRET_OUTPUT,
        submitted_at=NOW, duration_ms=10,
    )  # fmt: skip
    return NS(**{**values, **over})


class World:
    """Provider fakes with call counts. A value that is an Exception instance is raised."""

    def __init__(self, people, *, submissions=(), progress=None, labels=None):
        self.people = people
        self.submissions = list(submissions)
        self.progress = progress or {}
        self.labels = {PATH_A: "Path A", PATH_B: "Path B"} if labels is None else labels
        self.plan = NS(
            experiment_id=EXP,
            activities=[NS(activity_id=a, task_variant_id=VARIANT, condition_id=COND) for a in ACT],
        )
        self.roster = people
        self.calls: list[str] = []

    def _do(self, name, value):
        self.calls.append(name)
        if isinstance(value, Exception):
            raise value
        return value

    def providers(self) -> Providers:
        def progress(pid):
            value = self.progress.get(
                pid, NS(participant_id=pid, activities=(), session_finished_at=None)
            )
            return self._do("progress", value)

        ops = dict(
            list_participants=ProviderOp(
                "roster", lambda _e: self._do("roster", self.roster), not_found=(ExperimentGone,)
            ),
            get_definition_labels=ProviderOp(
                "labels",
                lambda request, ref: self._do(
                    "labels",
                    self.labels if isinstance(self.labels, Exception) else NS(labels=self.labels),
                ),
            ),
            get_execution_path=ProviderOp(
                "plan", lambda path, ref: self._do("plan", self.plan), technical=(Boom,)
            ),
            list_submissions=ProviderOp(
                "submissions", lambda e, p=None: self._do("submissions", self.submissions)
            ),
            get_progress=ProviderOp(
                "progress", progress, not_found=(ProgressMissing,), technical=(Boom,)
            ),
            list_interactions=ProviderOp("interactions", lambda *a: []),
        )
        return Providers(**ops)

    def overview(self, profile=DRAFTED, **replaced):
        providers = Providers(**{**self.providers().__dict__, **replaced})
        with read_snapshot(None, FixedClock(NOW), shared=False) as snap:
            return assembly.build_overview(snap, providers, profile, EXP, "minimum")


def _done(person, *activities):
    return NS(
        participant_id=person.participant_id,
        activities=tuple(_activity(a) for a in activities),
        session_finished_at=NOW,
    )


def test_each_participant_is_classified_from_their_own_submissions_only():
    # `list_submissions` returns the whole experiment. Without per-participant filtering the
    # other participants' records would make everyone inconsistent.
    a, b, c, d = (_person(code) for code in ("101", "102", "103", "104"))
    d = _person("104", path=None)
    world = World(
        [a, b, c, d],
        submissions=[_submission(a, x) for x in ACT] + [_submission(b, ACT[0])],
        progress={
            a.participant_id: _done(a, *ACT),
            b.participant_id: NS(
                participant_id=b.participant_id,
                activities=(_activity(ACT[0], "completed"), _activity(ACT[1], "in_progress")),
                session_finished_at=None,
            ),
        },
    )
    # b has one confirmed submission and a completed first activity, and is working on the second.
    out = world.overview()
    states = {r.participant_code: r for r in out.rows}
    assert states["101"].state.value is S.COMPLETED
    assert states["102"].state.value is S.IN_PROGRESS
    assert states["103"].state.value is S.NOT_STARTED
    assert states["104"].state.value is S.UNASSIGNED
    assert states["101"].count.model_dump(exclude_none=True) == {
        "kind": "fraction", "confirmed": 2, "planned": 2,
    }  # fmt: skip
    assert states["104"].count.kind == "dash"
    assert not out.coverage.integrity_warning and out.coverage.complete
    assert out.summary.counts[S.COMPLETED] == 1 and out.summary.counts[S.UNASSIGNED] == 1
    assert sum(out.summary.counts.values()) == 4


def test_one_row_per_roster_participant_in_a_deterministic_order_and_unassigned_skip_progress():
    people = [_person("B"), _person("A"), _person("C", path=None)]
    world = World(people)
    first = [r.participant_code for r in world.overview().rows]
    world.roster = list(reversed(people))
    assert first == [r.participant_code for r in world.overview().rows] == ["A", "B", "C"]
    # Two assigned participants share one plan and one label read; the third has no path.
    world.calls.clear()
    world.overview()
    assert world.calls.count("progress") == 2
    assert world.calls.count("plan") == 1 and world.calls.count("labels") == 1


def test_a_failed_progress_read_marks_only_that_participant_as_unknown():
    a, b = _person("101"), _person("102")
    world = World(
        [a, b],
        progress={a.participant_id: Boom(), b.participant_id: _done(b, *ACT)},
        submissions=[_submission(b, x) for x in ACT],
    )
    out = world.overview()
    rows = {r.participant_code: r for r in out.rows}
    assert (rows["101"].state.value, rows["101"].state.reason) == (
        S.UNKNOWN,
        "progress_read_failed",
    )
    assert rows["102"].state.value is S.COMPLETED
    assert rows["101"].inputs["progress"].status == "unavailable"
    assert rows["102"].inputs["progress"].status == "current"
    assert rows["101"].indicators == ["read_problem"] and rows["102"].indicators == []
    # The failed participant is counted as unknown, and the coverage names the progress source.
    assert out.summary.counts[S.UNKNOWN] == 1
    assert out.coverage.complete is False and out.coverage.affected_sources == ["progress"]
    progress = next(s for s in out.sources if s.source == "progress")
    assert (progress.status, progress.failed_reads, progress.reads) == ("unavailable", 1, 2)
    # No earlier state and no "stale" ever comes from the server.
    assert '"stale"' not in out.model_dump_json()


def _failing(source):
    def fail(*_args, **_kwargs):
        raise Boom

    return ProviderOp(source, fail, technical=(Boom,))


def test_a_failed_submissions_read_is_never_an_empty_set_or_a_zero_count():
    out = World([_person("101")]).overview(list_submissions=_failing("submissions"))
    row = out.rows[0]
    assert row.inputs["submissions"].status == "unavailable"
    assert row.count.kind == "unknown" and row.count.confirmed is None
    assert row.state.value is not S.NOT_STARTED  # silence is not read from a failed read


def test_roster_failure_gives_no_rows_and_no_counts_not_an_empty_roster():
    out = World([]).overview(list_participants=_failing("roster"))
    assert out.rows is None and out.summary.counts is None
    roster = next(s for s in out.sources if s.source == "roster")
    assert (roster.status, roster.cause) == ("unavailable", "provider_error")
    assert out.coverage.complete is False


def test_a_known_empty_experiment_differs_from_one_that_cannot_be_established():
    # Under the roster extension an empty list is a known empty roster with zero counts.
    empty = World([]).overview(DRAFTED)
    assert empty.rows == [] and all(v == 0 for v in empty.summary.counts.values())
    # Without it, an empty list needs the experiment to be found by its label.
    unverified = World([], labels={}).overview(CURRENT)
    assert unverified.rows is None and unverified.summary.counts is None
    found = World([], labels={EXP: "E"}).overview(CURRENT)
    assert found.rows == [] and found.summary.counts is not None


def test_an_unknown_experiment_raises_the_not_found_signal():
    world = World([])
    world.roster = ExperimentGone()
    with pytest.raises(ExperimentNotFoundForMonitoring):
        world.overview()


def test_a_missing_label_is_stated_and_never_replaced():
    a = _person("101")
    out = World([a], labels={}).overview()
    row = out.rows[0]
    assert row.path_name.status == "unavailable" and row.path_name.text is None
    assert str(PATH_A) not in row.path_name.model_dump_json()
    failed_out = World([a]).overview(get_definition_labels=_failing("labels"))
    assert failed_out.rows[0].path_name.status == "unavailable"
    assert failed_out.rows[0].inputs["labels"].status == "unavailable"
    assert failed_out.rows[0].indicators == ["read_problem"]


def test_raw_and_partial_output_never_appear_in_the_response():
    a = _person("101")
    world = World(
        [a],
        submissions=[_submission(a, ACT[0])],
        progress={a.participant_id: NS(
            participant_id=a.participant_id,
            activities=(_activity(ACT[0], "completed"),),
            session_finished_at=None,
        )},
    )  # fmt: skip
    text = json.dumps(world.overview().model_dump(mode="json"), ensure_ascii=False)
    assert SECRET_OUTPUT not in text and SECRET_PARTIAL not in text
    assert "raw_output" not in text and "partial_output" not in text and '"message"' not in text


def test_a_record_of_another_experiment_is_an_integrity_warning_without_content():
    a = _person("101")
    stray = _submission(a, ACT[0], experiment_id=uuid.uuid4())
    out = World([a], submissions=[stray]).overview()
    assert out.coverage.integrity_warning is True
    assert SECRET_OUTPUT not in out.model_dump_json()


def test_a_submission_of_a_participant_not_on_the_roster_is_unmatched_metadata_only():
    a, outsider = _person("101"), _person("999")
    out = World([a], submissions=[_submission(outsider, ACT[0])]).overview()
    assert [(u.kind, u.activity_id) for u in out.unmatched] == [("submission", ACT[0])]
    assert str(outsider.participant_id) not in out.model_dump_json()
    assert out.rows[0].state.value is not S.UNKNOWN or out.rows[0].state.reason != "conflicting"


def test_unmatched_and_excluded_records_make_coverage_incomplete_without_naming_a_source():
    a, outsider = _person("101"), _person("999")
    unmatched = World([a], submissions=[_submission(outsider, ACT[0])]).overview()
    stray = World([a], submissions=[_submission(a, ACT[0], experiment_id=uuid.uuid4())]).overview()
    for out in (unmatched, stray):
        assert out.coverage.complete is False and out.coverage.affected_sources == []
    assert unmatched.coverage.integrity_warning is False and unmatched.unmatched
    assert stray.coverage.integrity_warning is True and stray.unmatched == []


def test_an_unmatched_record_carries_configuration_times_and_duration_but_no_output():
    a, outsider = _person("101"), _person("999")
    moment = datetime(2026, 2, 3, 4, 5, tzinfo=UTC)
    record = _submission(outsider, ACT[0], submitted_at=moment, duration_ms=1234)
    world = World([a], submissions=[record], labels={PATH_A: "Path A", VARIANT: "Variant V"})
    out = world.overview()

    (entry,) = out.unmatched
    assert entry.duration_ms == 1234 and entry.submitted_at == moment
    assert entry.experienced.path_id == PATH_A and entry.experienced.definition_ref == REF
    assert entry.experienced.task_variant.name.text == "Variant V"
    # The condition has no label in the answer: stated as unavailable, not replaced.
    assert entry.experienced.condition.name.status == "unavailable"
    assert world.calls.count("labels") == 1  # the names ride on the existing label read
    text = out.model_dump_json()
    assert SECRET_OUTPUT not in text and str(outsider.participant_id) not in text


def test_an_unmatched_record_under_another_reference_gets_no_extra_label_call():
    a, outsider = _person("101"), _person("999")
    record = _submission(outsider, ACT[0], definition_ref=uuid.uuid4())
    world = World([a], submissions=[record])
    (entry,) = world.overview().unmatched
    assert entry.experienced.task_variant.name.status == "unavailable"
    assert world.calls.count("labels") == 1


def test_a_progress_envelope_of_another_participant_is_excluded_whole():
    a, b = _person("101"), _person("102")
    foreign = NS(
        participant_id=b.participant_id,
        activities=(_activity(ACT[0], "in_progress", started_at=NOW, duration_ms=987654),),
        session_finished_at=NOW,
    )
    world = World([a, b], progress={a.participant_id: foreign})
    out = world.overview()
    rows = {r.participant_code: r for r in out.rows}
    assert out.coverage.integrity_warning is True and out.coverage.complete is False
    assert rows["101"].state.value is S.UNKNOWN
    assert "progress_envelope_match" in rows["101"].state.missing_evidence
    assert "987654" not in out.model_dump_json() and out.unmatched == []
