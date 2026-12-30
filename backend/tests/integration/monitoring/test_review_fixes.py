# ruff: noqa: F811  (imported pytest fixtures are re-declared as test arguments)
"""Review fixes of PR #71 over the real services on PostgreSQL: MC-19 only with every planned
confirmation, coverage with integrity and unmatched records, the unmatched section living in the
overview alone, and the progress envelope check (Spec 05 design, decision table steps 2, 6, 7)."""

import json
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import OperationalError

from app.modules.monitoring.gateways import ProviderOp
from app.modules.monitoring.providers import real_providers
from tests.integration.monitoring.test_detail_endpoint import (  # noqa: F401  (fixtures)
    _detail,
    _fail,
    _finish,
    _providers,
    _use,
    plan,
    runtime,
)
from tests.integration.monitoring.test_overview_endpoint import (  # noqa: F401  (fixtures)
    client,
    counted,
)
from tests.integration.runtime.test_contract_real_providers import (  # noqa: F401  (fixtures)
    _assigned,
    committed_engine,
    db,
    definition,
    new_session,
    real_lock,
)


def _overview(experiment_id) -> str:
    return f"/api/v1/researcher/experiments/{experiment_id}/monitoring/overview"


def _classes(body) -> set[str]:
    return {m["message_class"] for m in body["messages"]}


def _row(body, pid):
    return next(r for r in body["rows"] if r["participant_id"] == str(pid))


def _without_finish():
    real = real_providers().get_progress

    def strip(session, participant_id):
        progress = real.call(session, participant_id)
        return progress.model_copy(update={"session_finished_at": None})

    return ProviderOp("progress", strip, real.not_found)


def test_mc19_is_used_only_when_every_planned_activity_is_confirmed(
    client, runtime, plan, db, definition, clock
):
    all_done, one_done = _assigned(db, definition), _assigned(db, definition)
    _finish(runtime, plan, all_done, clock, count=2)
    _finish(runtime, plan, one_done, clock, count=1)
    _use(_providers(get_progress=_without_finish()))

    detail = client.get(_detail(definition.experiment_id, all_done)).json()
    overview = client.get(_overview(definition.experiment_id)).json()

    # Both confirmed from successful reads, only the finish value missing.
    assert detail["participant"]["state"]["message_class"] == "MC-19"
    assert _row(overview, all_done)["state"]["message_class"] == "MC-19"
    # One of two confirmed: not "all planned activities have a confirmed submission".
    assert _row(overview, one_done)["state"]["message_class"] is None  # in progress, no MC-19

    # The submissions read fails: nothing proves the confirmations, so it is MC-8.
    _use(
        _providers(
            get_progress=_without_finish(), list_submissions=ProviderOp("submissions", _fail)
        )
    )
    failed_detail = client.get(_detail(definition.experiment_id, all_done)).json()
    failed_overview = client.get(_overview(definition.experiment_id)).json()
    assert failed_detail["participant"]["state"]["message_class"] == "MC-8"
    assert _row(failed_overview, all_done)["state"]["message_class"] == "MC-8"
    partial = _row(failed_overview, one_done)["state"]
    assert partial["value"] == "unknown" and partial["message_class"] == "MC-8"


def test_an_excluded_record_makes_coverage_incomplete_in_both_loads_without_naming_a_source(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)
    real = real_providers().list_submissions
    foreign_experiment = uuid.uuid4()

    def with_stray(session, experiment_id, participant_id=None):
        records = real.call(session, experiment_id, participant_id)
        stray = records[0].model_copy(
            update={"experiment_id": foreign_experiment, "submission_id": uuid.uuid4()}
        )
        return [*records, stray]

    _use(_providers(list_submissions=ProviderOp("submissions", with_stray)))

    detail = client.get(_detail(definition.experiment_id, pid))
    overview = client.get(_overview(definition.experiment_id))

    for response in (detail, overview):
        coverage = response.json()["coverage"]
        assert coverage == {"complete": False, "affected_sources": [], "integrity_warning": True}
        assert "MC-22" in _classes(response.json())
        assert str(foreign_experiment) not in response.text


def test_a_progress_row_that_fails_the_match_is_unmatched_in_the_overview_only(
    client, runtime, plan, db, definition, clock, new_session
):
    pid = _assigned(db, definition)
    runtime.start_current(pid, None)
    real = real_providers().get_progress
    odd_condition = uuid.uuid4()

    def other_condition(session, participant_id):
        progress = real.call(session, participant_id)
        if participant_id != pid:  # other participants of the shared experiment stay matched
            return progress
        rows = tuple(
            a.model_copy(update={"condition_id": odd_condition}) for a in progress.activities
        )
        return progress.model_copy(update={"activities": rows})

    _use(_providers(get_progress=ProviderOp("progress", other_condition, real.not_found)))

    detail = client.get(_detail(definition.experiment_id, pid)).json()
    overview = client.get(_overview(definition.experiment_id)).json()

    # The detail lists no unmatched record and no MC-24, but the participant is still conflicting
    # and the coverage still incomplete.
    assert "unmatched" not in detail
    assert "MC-24" not in _classes(detail)
    assert detail["participant"]["state"]["value"] == "unknown"
    assert detail["participant"]["state"]["reason"] == "conflicting"
    assert detail["coverage"]["complete"] is False and detail["coverage"]["affected_sources"] == []
    assert detail["coverage"]["integrity_warning"] is False

    first = plan.activities[0].activity_id
    ours = [
        u
        for u in overview["unmatched"]
        if u["experienced"]["condition"]["id"] == str(odd_condition)
    ]
    (entry,) = ours
    assert entry["kind"] == "progress" and entry["activity_id"] == str(first)
    assert entry["experienced"]["condition"]["id"] == str(odd_condition)
    assert entry["experienced"]["condition"]["name"]["status"] == "unavailable"
    assert entry["experienced"]["task_variant"]["name"]["status"] == "available"
    assert entry["experienced"]["path_id"] and entry["experienced"]["definition_ref"]
    # The times and duration are the recorded ones, an absent value stays absent.
    recorded = next(a for a in real.call(new_session(), pid).activities if a.activity_id == first)
    assert entry["started_at"] is not None
    assert (entry["ended_at"] is None) == (recorded.ended_at is None)
    assert entry["duration_ms"] == recorded.duration_ms
    assert "partial_output" not in json.dumps(overview) and "raw_output" not in json.dumps(overview)
    assert "MC-24" in _classes(overview)
    assert overview["coverage"]["complete"] is False
    assert overview["coverage"]["affected_sources"] == []


def test_an_unmatched_submission_of_a_non_roster_participant_makes_overview_coverage_incomplete(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1, output="UNMATCHED-OUTPUT-MARK")
    real = real_providers().list_submissions
    outsider = uuid.uuid4()

    def with_outsider(session, experiment_id, participant_id=None):
        records = real.call(session, experiment_id, participant_id)
        if participant_id is not None:
            return records
        ghost = records[0].model_copy(
            update={"participant_id": outsider, "submission_id": uuid.uuid4()}
        )
        return [*records, ghost]

    _use(_providers(list_submissions=ProviderOp("submissions", with_outsider)))

    response = client.get(_overview(definition.experiment_id))

    body = response.json()
    (entry,) = body["unmatched"]
    assert entry["kind"] == "submission" and entry["submitted_at"] and entry["duration_ms"] >= 0
    assert body["coverage"]["complete"] is False and body["coverage"]["affected_sources"] == []
    assert "UNMATCHED-OUTPUT-MARK" not in response.text and str(outsider) not in response.text
    assert _row(body, pid)["state"]["value"] != "unknown"  # the unmatched record is not attached


def _foreign_envelope(target, other):
    """get_progress answers for `target` with the result of `other`, with marked values."""
    real = real_providers().get_progress
    marked_condition, marked_variant = uuid.uuid4(), uuid.uuid4()

    def swapped(session, participant_id):
        if participant_id != target:
            return real.call(session, participant_id)
        theirs = real.call(session, other)
        rows = tuple(
            a.model_copy(
                update={
                    "partial_output": "OTHER-PARTICIPANT-PARTIAL",
                    "started_at": datetime(2031, 5, 5, tzinfo=UTC),
                    "ended_at": datetime(2031, 5, 6, tzinfo=UTC),
                    "duration_ms": 987654321,
                    "condition_id": marked_condition,
                    "task_variant_id": marked_variant,
                }
            )
            for a in theirs.activities
        )
        return theirs.model_copy(update={"activities": rows})

    markers = ["OTHER-PARTICIPANT-PARTIAL", "2031", "987654321", str(marked_condition),
               str(marked_variant), str(other)]  # fmt: skip
    return ProviderOp("progress", swapped, real.not_found), markers


def test_a_progress_result_for_another_participant_is_excluded_in_detail_and_overview(
    client, runtime, plan, db, definition, clock
):
    target, other = _assigned(db, definition), _assigned(db, definition)  # same path
    runtime.start_current(other, None)
    op, markers = _foreign_envelope(target, other)
    _use(_providers(get_progress=op))

    detail = client.get(_detail(definition.experiment_id, target))
    overview = client.get(_overview(definition.experiment_id))

    body = detail.json()
    assert body["coverage"] == {
        "complete": False,
        "affected_sources": [],
        "integrity_warning": True,
    }
    assert "MC-22" in _classes(body)
    assert body["participant"]["state"]["value"] == "unknown"
    assert "progress_envelope_match" in body["participant"]["state"]["missing_evidence"]
    assert all(
        o["partial_output"] is None and o["experienced"] is None for o in body["occurrences"]
    )
    assert all(o["status"] != "in_progress" for o in body["occurrences"])
    for marker in markers:
        assert marker not in detail.text

    rows = overview.json()
    assert rows["coverage"]["integrity_warning"] is True and rows["coverage"]["complete"] is False
    assert _row(rows, target)["state"]["value"] == "unknown"
    assert _row(rows, other)["state"]["value"] == "in_progress"  # their own read is untouched
    assert rows["unmatched"] == []
    for marker in markers[:-1]:  # the other's id is a legitimate route key of their own row
        assert marker not in overview.text


def _other_reference(kind: str, target, reference):
    """The target's reads plus one record under `reference`, and a labels read that fails for
    that reference only. Returns the replaced providers and the references labels were read for."""
    real = real_providers()
    outside = {
        "foreign_experiment": {"experiment_id": uuid.uuid4()},
        "foreign_participant": {"participant_id": uuid.uuid4()},
        "in_scope": {},
    }
    asked: list[uuid.UUID] = []

    def submissions(*args, **kwargs):
        found = real.list_submissions.call(*args, **kwargs)
        extra = found[0].model_copy(
            update={
                "submission_id": uuid.uuid4(),
                "definition_ref": reference,
                "raw_output": "OUT-OF-SCOPE-OUTPUT",
                **outside[kind.removeprefix("submission_")],
            }
        )
        return [*found, extra]

    def progress(session, participant_id):
        result = real.get_progress.call(session, participant_id)
        extra = result.activities[0].model_copy(
            update={
                "definition_ref": reference,
                "partial_output": "OUT-OF-SCOPE-OUTPUT",
                "experiment_id": uuid.uuid4(),
            }
        )
        return result.model_copy(update={"activities": (*result.activities, extra)})

    def labels(session, request, definition_ref):
        asked.append(definition_ref)
        if definition_ref == reference:
            raise OperationalError("labels", {}, Exception("labels"))
        return real.get_definition_labels.call(session, request, definition_ref)

    replaced = {
        "get_definition_labels": ProviderOp("labels", labels, real.get_definition_labels.not_found)
    }
    if kind == "progress_foreign_experiment":
        replaced["get_progress"] = ProviderOp("progress", progress, real.get_progress.not_found)
    else:
        replaced["list_submissions"] = ProviderOp(
            "submissions", submissions, real.list_submissions.not_found
        )
    return _providers(**replaced), asked


@pytest.mark.parametrize(
    "kind",
    [
        "submission_foreign_experiment",
        "submission_foreign_participant",
        "progress_foreign_experiment",
    ],
)
def test_an_excluded_record_never_triggers_a_label_read(
    client, runtime, plan, db, definition, clock, kind
):
    target, reference = _assigned(db, definition), uuid.uuid4()
    _finish(runtime, plan, target, clock, count=1)
    providers, asked = _other_reference(kind, target, reference)
    _use(providers)

    response = client.get(_detail(definition.experiment_id, target))

    body = response.json()
    assert asked == [definition.ref]  # never the reference of the excluded record
    assert {s["source"]: s["status"] for s in body["sources"]}["labels"] == "current"
    assert all(o["inputs"]["labels"]["status"] == "current" for o in body["occurrences"])
    # Still reported as withheld, without naming a source or showing any of it.
    assert body["coverage"] == {
        "complete": False,
        "affected_sources": [],
        "integrity_warning": True,
    }
    assert "OUT-OF-SCOPE-OUTPUT" not in response.text and str(reference) not in response.text


def test_an_in_scope_mismatched_record_keeps_its_label_read(
    client, runtime, plan, db, definition, clock
):
    target, reference = _assigned(db, definition), uuid.uuid4()
    _finish(runtime, plan, target, clock, count=1)
    providers, asked = _other_reference("submission_in_scope", target, reference)
    _use(providers)

    body = client.get(_detail(definition.experiment_id, target)).json()

    assert sorted(asked, key=str) == sorted([definition.ref, reference], key=str)
    assert len(body["mismatched_submissions"]) == 1
    assert body["coverage"]["affected_sources"] == ["labels"]
    assert body["coverage"]["integrity_warning"] is False
