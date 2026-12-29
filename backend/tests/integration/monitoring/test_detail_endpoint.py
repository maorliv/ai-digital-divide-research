# ruff: noqa: F811  (imported pytest fixtures are re-declared as test arguments)
"""The participant detail load through HTTP over the real services on a committed PostgreSQL
database (Spec 05 task 4.2: IT-7, IT-13, IT-17) and the freshness and message-class rules of
task 4.3 (UT-12, 13.4, 13.7)."""

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.main import app
from app.modules.experiments import service as real_experiments
from app.modules.monitoring import router as monitoring_router
from app.modules.monitoring.assumptions import CURRENT, DRAFTED
from app.modules.monitoring.gateways import ProviderOp, Providers
from app.modules.monitoring.providers import real_providers
from app.modules.participants import service as real_participants
from app.modules.runtime.service import RuntimeService
from tests.integration.monitoring.test_overview_endpoint import (  # noqa: F401  (fixtures)
    client,
    counted,
)
from tests.integration.runtime.test_contract_real_providers import (  # noqa: F401  (fixtures)
    Definition,
    _assigned,
    committed_engine,
    db,
    definition,
    new_session,
    real_lock,
)

# Markup, line breaks, edge whitespace and mixed Hebrew and English, stored and returned as is.
OUTPUT = "  <b>bold</b> & <script>x</script>\r\nשורה שנייה  two  \n\n\tend  "


def _detail(experiment_id, participant_id, generation: int | None = None) -> str:
    url = f"/api/v1/researcher/experiments/{experiment_id}/monitoring/participants/{participant_id}"
    return url if generation is None else f"{url}?request_generation={generation}"


def _providers(**replaced: ProviderOp) -> Providers:
    return Providers(**{**real_providers().__dict__, **replaced})


def _use(providers: Providers) -> None:
    app.dependency_overrides[monitoring_router.get_providers] = lambda: providers


def _fail(*_args, **_kwargs):
    raise OperationalError("SELECT secret-detail-text", {}, Exception("secret-detail-text"))


@pytest.fixture
def runtime(new_session, clock):
    clock.set(datetime.now(UTC) + timedelta(hours=1))
    return RuntimeService(new_session(), clock, real_participants, real_experiments)


@pytest.fixture
def plan(new_session, definition):
    return real_experiments.get_execution_path(
        new_session(), definition.path_ids[0], definition.ref
    )


def _finish(runtime, plan, participant_id, clock, count=2, output=OUTPUT):
    activity_id = None
    for index in range(count):
        started = runtime.start_current(participant_id, activity_id)
        runtime.submit(participant_id, started.activity_id, uuid.uuid4(), output, clock.now())
        if index + 1 < count:
            activity_id = plan.activities[index + 1].activity_id
    return plan.activities


def test_membership_outcomes_are_told_apart(client, db, definition):
    member = _assigned(db, definition)
    other = db.experiment(paths=0).experiment_id
    stranger = db.participant(other)

    ok = client.get(_detail(definition.experiment_id, member))
    unknown = client.get(_detail(definition.experiment_id, uuid.uuid4()))
    foreign = client.get(_detail(definition.experiment_id, stranger))
    no_experiment = client.get(_detail(uuid.uuid4(), member))

    assert ok.status_code == 200 and ok.headers["cache-control"] == "no-store"
    # An unknown participant and one of another experiment are the same response.
    assert unknown.status_code == foreign.status_code == 404
    assert unknown.json() == foreign.json() == {"detail": {"code": "participant_not_in_experiment"}}
    assert unknown.headers["cache-control"] == "no-store"
    assert no_experiment.status_code == 404
    assert no_experiment.json() == {"detail": {"code": "experiment_not_found"}}
    assert client.get(_detail(definition.experiment_id, "not-an-id")).status_code == 422


def test_every_planned_occurrence_is_listed_with_its_outputs_and_timing(
    client, counted, runtime, plan, db, definition, clock
):
    done, working = _assigned(db, definition), _assigned(db, definition)
    _finish(runtime, plan, done, clock)
    runtime.start_current(working, None)
    _, calls = counted

    body = client.get(_detail(definition.experiment_id, done)).json()

    # L2 documented calls: roster, plan, labels, progress and submissions once each.
    assert calls == {"roster": 1, "plan": 1, "labels": 1, "progress": 1, "submissions": 1}
    assert body["plan"] == {
        "status": "resolved", "cause": None, "reference_source": "assignment",
        "definition_ref": str(definition.ref),
    }  # fmt: skip
    occurrences = body["occurrences"]
    assert [o["activity_id"] for o in occurrences] == [str(a.activity_id) for a in plan.activities]
    assert [o["position"] for o in occurrences] == [a.position for a in plan.activities]
    first = occurrences[0]
    assert first["status"] == "completed"
    assert first["planned"]["ai_access_allowed"] is plan.activities[0].ai_access_allowed
    assert first["planned"]["task_variant"]["name"]["status"] == "available"
    assert first["experienced"]["task_variant"]["id"] == str(plan.activities[0].task_variant_id)
    assert first["permission"]["status"] in ("allowed", "not_allowed")
    assert first["permission"]["chat_available"] is False  # minimum scope
    assert first["submissions_state"] == "present"
    assert first["timing"]["marker"] == "values"
    fields = {(v["field"], v["source"]) for v in first["timing"]["values"]}
    assert ("duration_ms", "get_progress") in fields
    assert ("submitted_at", "list_submissions") in fields
    assert body["participant"]["state"]["value"] == "completed"
    assert {s["source"]: s["status"] for s in body["sources"]} == {
        "roster": "current", "labels": "current", "plan": "current",
        "progress": "current", "submissions": "current",
    }  # fmt: skip
    assert all(s["read_marker"] for s in body["sources"])

    # Another participant's outputs never reach this detail, and a working one differs.
    other = client.get(_detail(definition.experiment_id, working)).json()
    assert [o["status"] for o in other["occurrences"]] == ["in_progress", "not_started"]
    assert other["occurrences"][1]["timing"]["marker"] == "yet_to_start"
    assert other["occurrences"][1]["submissions_state"] == "none_recorded"
    assert other["occurrences"][1]["partial_output_state"] == "none_recorded"
    assert other["occurrences"][0]["timing"]["marker"] == "measurement_in_progress"


def test_output_text_is_returned_exactly_as_stored(client, runtime, plan, db, definition, clock):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)

    body = client.get(_detail(definition.experiment_id, pid)).json()

    stored = body["occurrences"][0]["submissions"][0]
    assert stored["raw_output"] == OUTPUT  # no trimming, normalization or markup handling
    assert stored["repeated"] is False and stored["submission_id"] and stored["submitted_at"]


def test_a_partial_output_is_labelled_apart_from_the_confirmed_one(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    runtime.start_current(pid, None)
    real = real_providers().get_progress

    def with_partial(session, participant_id):
        progress = real.call(session, participant_id)
        rows = tuple(
            a.model_copy(update={"partial_output": "  draft \n"}) for a in progress.activities
        )
        return progress.model_copy(update={"activities": rows})

    _use(_providers(get_progress=ProviderOp("progress", with_partial, real.not_found)))

    first = client.get(_detail(definition.experiment_id, pid)).json()["occurrences"][0]

    assert first["partial_output"] == {"text": "  draft \n"}
    assert first["partial_output_state"] == "present"
    assert first["submissions"] == [] and first["submissions_state"] == "none_recorded"


def test_a_failed_progress_read_is_unavailable_and_never_not_started(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock)
    _use(_providers(get_progress=ProviderOp("progress", _fail)))

    body = client.get(_detail(definition.experiment_id, pid)).json()

    header = body["participant"]["state"]
    assert header["value"] == "unknown" and header["reason"] == "progress_read_failed"
    assert header["message_class"] == "MC-8"
    for occurrence in body["occurrences"]:
        assert occurrence["status"] != "not_started"
        assert occurrence["timing"]["marker"] == "read_failed"
        assert occurrence["partial_output_state"] == "unavailable"
        assert occurrence["submissions_state"] == "present"  # the other source still shows
    statuses = {s["source"]: s for s in body["sources"]}
    assert statuses["progress"]["status"] == "unavailable"
    assert statuses["submissions"]["status"] == "current"
    assert "secret-detail-text" not in json.dumps(body)


def test_a_failed_submissions_read_is_unavailable_and_never_empty(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock)
    _use(_providers(list_submissions=ProviderOp("submissions", _fail)))

    body = client.get(_detail(definition.experiment_id, pid)).json()

    assert {o["submissions_state"] for o in body["occurrences"]} == {"unavailable"}
    assert all(o["submissions"] == [] for o in body["occurrences"])
    assert {m["message_class"] for m in body["messages"]} >= {"MC-7", "MC-13"}


def test_a_submission_without_a_progress_row_is_conflicting_never_not_started(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)
    real = real_providers().get_progress

    def without_rows(session, participant_id):
        progress = real.call(session, participant_id)
        return progress.model_copy(update={"activities": ()})

    _use(_providers(get_progress=ProviderOp("progress", without_rows, real.not_found)))

    body = client.get(_detail(definition.experiment_id, pid)).json()

    assert body["occurrences"][0]["status"] == "conflicting"
    assert body["occurrences"][0]["status"] != "not_started"
    assert body["participant"]["state"]["value"] == "unknown"


def test_one_of_two_conflicting_confirmations_that_fails_the_plan_match_still_conflicts(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)
    real = real_providers().list_submissions

    def doubled(session, experiment_id, participant_id=None):
        records = real.call(session, experiment_id, participant_id)
        # A second confirmation for the same activity that records another condition.
        extra = [
            r.model_copy(update={"submission_id": uuid.uuid4(), "condition_id": uuid.uuid4()})
            for r in records
        ]
        return [*records, *extra]

    _use(_providers(list_submissions=ProviderOp("submissions", doubled)))

    body = client.get(_detail(definition.experiment_id, pid)).json()

    first = body["occurrences"][0]
    # The matching one is the only submission of the occurrence, yet the pair is a conflict.
    assert len(first["submissions"]) == 1
    assert first["status"] == "conflicting"
    assert len(body["mismatched_submissions"]) == 1
    assert body["participant"]["state"]["value"] == "unknown"
    assert "conflicting_confirmations" in body["participant"]["state"]["conflicts"]
    assert "MC-23" in {m["message_class"] for m in body["messages"]}

    overview = client.get(
        f"/api/v1/researcher/experiments/{definition.experiment_id}/monitoring/overview"
    ).json()
    row = next(r for r in overview["rows"] if r["participant_id"] == str(pid))
    assert row["state"]["value"] == "unknown"
    assert "conflicting_confirmations" in row["state"]["conflicts"]


def test_the_same_duration_from_two_operations_is_shown_twice_and_never_reconciled(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)
    real = real_providers().list_submissions

    def shifted(session, experiment_id, participant_id=None):
        return [
            r.model_copy(update={"duration_ms": r.duration_ms + 7})
            for r in real.call(session, experiment_id, participant_id)
        ]

    _use(_providers(list_submissions=ProviderOp("submissions", shifted)))

    timing = client.get(_detail(definition.experiment_id, pid)).json()["occurrences"][0]["timing"]

    durations = [(v["source"], v["value"]) for v in timing["values"] if v["field"] == "duration_ms"]
    assert {source for source, _ in durations} == {"get_progress", "list_submissions"}
    assert len({value for _, value in durations}) == 2 and timing["durations_differ"] is True


def test_without_plan_access_the_submitted_occurrences_stand_apart_and_the_plan_appears_later(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)
    app.dependency_overrides[monitoring_router.get_profile] = lambda: CURRENT

    body = client.get(_detail(definition.experiment_id, pid)).json()

    assert body["plan"]["status"] == "unavailable" and body["plan"]["cause"] == "not_authorized"
    assert [o["planned"] for o in body["occurrences"]] == [None]  # only what Runtime returned
    assert body["occurrences"][0]["permission"]["status"] == "unavailable"
    assert [s["activity_id"] for s in body["submitted_without_plan"]] == [
        str(plan.activities[0].activity_id)
    ]
    assert body["submitted_without_plan"][0]["submission"]["raw_output"] == OUTPUT
    assert body["mismatched_submissions"] == []
    assert "MC-9" in {m["message_class"] for m in body["messages"]}

    app.dependency_overrides[monitoring_router.get_profile] = lambda: DRAFTED
    later = client.get(_detail(definition.experiment_id, pid)).json()
    assert later["plan"]["status"] == "resolved" and len(later["occurrences"]) == len(
        plan.activities
    )
    assert later["submitted_without_plan"] == []


def test_an_unreadable_plan_states_its_cause(client, runtime, plan, db, definition):
    pid = _assigned(db, definition)
    _use(_providers(get_execution_path=ProviderOp("plan", _fail)))

    body = client.get(_detail(definition.experiment_id, pid)).json()

    assert body["plan"]["status"] == "unavailable" and body["plan"]["cause"] == "provider_error"
    assert body["occurrences"] == []  # no occurrence is inferred without a plan or a record


def test_an_unrecognized_path_is_a_distinct_cause(client, db, definition):
    pid = _assigned(db, definition)
    real = real_providers().get_execution_path

    def unknown_path(session, path_id, definition_ref):
        return real.call(session, uuid.uuid4(), definition_ref)

    _use(_providers(get_execution_path=ProviderOp("plan", unknown_path, real.not_found)))

    plan_dto = client.get(_detail(definition.experiment_id, pid)).json()["plan"]

    assert plan_dto["cause"] == "not_recognized"


def test_an_unassigned_participant_has_no_occurrences_and_no_runtime_reads(
    client, counted, db, definition
):
    pid = db.participant(definition.experiment_id)
    _, calls = counted

    body = client.get(_detail(definition.experiment_id, pid)).json()

    assert body["participant"]["state"]["value"] == "unassigned"
    assert body["occurrences"] == [] and body["plan"]["status"] == "not_applicable"
    assert calls == {"roster": 1}


def test_an_unreadable_roster_leaves_membership_unestablished(client, db, definition):
    pid = _assigned(db, definition)
    _use(_providers(list_participants=ProviderOp("roster", _fail)))

    response = client.get(_detail(definition.experiment_id, pid))

    body = response.json()
    assert response.status_code == 200
    assert body["participant"] is None and body["occurrences"] is None
    assert (
        body["sources"][0]["source"] == "roster" and body["sources"][0]["status"] == "unavailable"
    )


def test_the_request_generation_is_echoed_and_the_snapshot_states_its_marker(
    client, db, definition
):
    pid = _assigned(db, definition)

    detail = client.get(_detail(definition.experiment_id, pid, generation=7)).json()
    overview = client.get(
        f"/api/v1/researcher/experiments/{definition.experiment_id}/monitoring/overview"
        "?request_generation=3"
    ).json()
    plain = client.get(_detail(definition.experiment_id, pid)).json()

    assert detail["snapshot"]["request_generation"] == 7
    assert overview["snapshot"]["request_generation"] == 3
    assert plain["snapshot"]["request_generation"] is None
    assert (
        detail["snapshot"]["consistency"] == "shared_snapshot" and detail["snapshot"]["read_marker"]
    )
    assert client.get(_detail(definition.experiment_id, pid, generation=-1)).status_code == 422


def test_a_recovered_source_clears_its_unavailable_status(client, db, definition):
    pid = _assigned(db, definition)
    _use(_providers(get_progress=ProviderOp("progress", _fail)))
    failed = client.get(_detail(definition.experiment_id, pid)).json()
    assert {s["source"]: s["status"] for s in failed["sources"]}["progress"] == "unavailable"

    _use(real_providers())
    healed = client.get(_detail(definition.experiment_id, pid)).json()

    assert {s["source"]: s["status"] for s in healed["sources"]}["progress"] == "current"
    assert (
        healed["coverage"]["complete"] is True
        and healed["participant"]["state"]["value"] != "unknown"
    )


def test_message_classes_are_present_in_overview_and_detail_responses(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1)
    _use(_providers(get_progress=ProviderOp("progress", _fail)))

    overview = client.get(
        f"/api/v1/researcher/experiments/{definition.experiment_id}/monitoring/overview"
    ).json()
    detail = client.get(_detail(definition.experiment_id, pid)).json()

    row = next(r for r in overview["rows"] if r["participant_id"] == str(pid))
    assert row["state"]["message_class"] == "MC-8"
    classes = {m["message_class"] for m in overview["messages"]}
    assert {"MC-7", "MC-13"} <= classes
    assert {"MC-7", "MC-13", "MC-11", "MC-5"} <= {m["message_class"] for m in detail["messages"]}
    # A message is a class code only: no sentence, no identifier of a failure, no content.
    for message in (*overview["messages"], *detail["messages"]):
        assert set(message) == {"message_class", "source", "participant_id", "activity_id"}
        assert message["message_class"].startswith("MC-")
    assert "secret-detail-text" not in json.dumps([overview, detail])


def test_a_recorded_failure_and_a_read_problem_use_different_message_classes(
    client, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    runtime.start_current(pid, None)
    real = real_providers().get_progress

    def failed_row(session, participant_id):
        progress = real.call(session, participant_id)
        rows = tuple(a.model_copy(update={"state": "failed"}) for a in progress.activities)
        return progress.model_copy(update={"activities": rows})

    _use(_providers(get_progress=ProviderOp("progress", failed_row, real.not_found)))

    body = client.get(_detail(definition.experiment_id, pid)).json()

    classes = {m["message_class"] for m in body["messages"]}
    assert "MC-12" in classes and "MC-13" not in classes
    assert body["occurrences"][0]["technical_failure"] is True
    assert "technical_failure" in body["participant"]["indicators"]
    assert "read_problem" not in body["participant"]["indicators"]


def test_no_code_output_or_message_reaches_an_operational_log(
    client, caplog, runtime, plan, db, definition, clock
):
    pid = _assigned(db, definition)
    _finish(runtime, plan, pid, clock, count=1, output="OUTPUT-IN-LOG-CHECK")
    code = db.participant_row(pid).code
    leaking = OperationalError(f"SELECT {code} LEAK-MARK", {}, Exception(code))

    def boom(*_args, **_kwargs):
        raise leaking

    experiment = definition.experiment_id
    caplog.set_level(logging.DEBUG)
    urls = [
        _detail(experiment, pid),
        _detail(experiment, uuid.uuid4()),
        _detail(uuid.uuid4(), pid),
        f"/api/v1/researcher/experiments/{experiment}/monitoring/overview",
        f"/api/v1/researcher/experiments/{uuid.uuid4()}/monitoring/overview",
    ]
    for source in ("list_participants", "get_definition_labels", "get_execution_path",
                   "list_submissions", "get_progress"):  # fmt: skip
        op = getattr(real_providers(), source)
        _use(_providers(**{source: ProviderOp(op.source, boom, op.not_found)}))
        for url in urls:
            response = client.get(url)
            # The code is shown to the researcher on purpose. Logs and URLs must not carry it.
            assert "LEAK-MARK" not in response.text
            assert response.status_code in (200, 404)

    assert code not in caplog.text
    assert "OUTPUT-IN-LOG-CHECK" not in caplog.text and "LEAK-MARK" not in caplog.text
    assert "monitoring read source=" in caplog.text  # the failures were logged, content-free


def test_the_endpoints_exist_only_under_the_researcher_route_area(client, db, definition):
    paths = [p for p in app.openapi()["paths"] if "/monitoring" in p]

    assert len(paths) >= 2
    assert all(p.startswith("/api/v1/researcher/experiments/") for p in paths)
    # Neither a participant-facing prefix nor a bare prefix reaches them, and no path segment
    # takes a participant code, an output or a message.
    for variant in ("/api/v1/experiments", "/api/v1/participant", "/api/v1"):
        url = f"{variant}/{definition.experiment_id}/monitoring/overview"
        assert client.get(url).status_code == 404
    assert all("{code}" not in p and "{participant_code}" not in p for p in paths)
