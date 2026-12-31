"""Message decision table of the history load (Spec 05 task 7.1: UT-7, IT-11 logic, IT-12, IT-15,
IT-16 logic). Fakes run under the `per_source` snapshot, so no database is needed. The same load
runs on real PostgreSQL in `tests/integration/monitoring/test_history_endpoint.py`."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest

from app.core.clock import FixedClock
from app.modules.monitoring import history
from app.modules.monitoring.assumptions import (
    CURRENT,
    DRAFTED,
    FULL_HISTORY,
    Capability,
    ContractProfile,
)
from app.modules.monitoring.errors import (
    ExperimentNotFoundForMonitoring,
    ParticipantNotInExperiment,
)
from app.modules.monitoring.gateways import ProviderOp, Providers
from app.modules.monitoring.snapshot import read_snapshot

EXP, REF, PATH = (uuid.uuid4() for _ in range(3))
PERSON, OTHER = uuid.uuid4(), uuid.uuid4()
A1, A2, STRAY = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
CONTENT = "  <b>text</b>\r\n  two  lines \n"


class ExperimentGone(Exception):
    pass


class StoreError(Exception):
    pass


class Boom(Exception):
    pass


def _record(activity_id, sequence, sender="participant", participant_id=PERSON, content=CONTENT):
    return NS(
        interaction_id=uuid.uuid4(), participant_id=participant_id, activity_id=activity_id,
        sequence=sequence, sender=sender, content=content, created_at=NOW,
    )  # fmt: skip


def _submission(activity_id, submission_id=None, **over):
    values = dict(
        experiment_id=EXP, participant_id=PERSON, path_id=PATH, definition_ref=REF,
        activity_id=activity_id, submission_id=submission_id or uuid.uuid4(),
        task_variant_id=uuid.uuid4(), condition_id=uuid.uuid4(), submitted_at=NOW,
        duration_ms=1, raw_output="SECRET-ANSWER",
    )  # fmt: skip
    return NS(**{**values, **over})


def _row(activity_id, position, **over):
    values = dict(
        activity_id=activity_id, position=position, experiment_id=EXP, path_id=PATH,
        definition_ref=REF, task_variant_id=uuid.uuid4(), condition_id=uuid.uuid4(),
        state="in_progress", started_at=NOW, ended_at=None, duration_ms=None,
    )  # fmt: skip
    return NS(**{**values, **over})


def _person():
    return NS(
        participant_id=PERSON, participant_code="P1", assigned_path_id=PATH, definition_ref=REF
    )


class World:
    """Provider fakes with call counts. A value that is an Exception instance is raised."""

    def __init__(
        self, *, records=(), submissions=(), rows=None, plan=True, roster=None, progress=None
    ):
        self.records = records
        self.submissions = submissions
        self.rows = [_row(A1, 1), _row(A2, 2)] if rows is None else rows
        self.plan = plan
        self.roster = (
            [_person()]
            if roster is None
            else roster
        )  # fmt: skip
        self.progress = progress
        self.calls: list[str] = []

    def _do(self, name, value):
        self.calls.append(name)
        if isinstance(value, Exception):
            raise value
        return value

    def providers(self) -> Providers:
        def progress(pid):
            value = self.progress or NS(
                participant_id=pid, activities=self.rows, session_finished_at=None
            )
            return self._do("progress", value)

        def path(*_):
            plan = NS(
                experiment_id=EXP,
                activities=[
                    NS(activity_id=r.activity_id, position=r.position, task_variant_id=None,
                       condition_id=None, task_id=None, ai_access_allowed=True)
                    for r in self.rows
                ],
            )  # fmt: skip
            return self._do("plan", Boom() if self.plan is False else plan)

        return Providers(
            list_participants=ProviderOp(
                "roster", lambda _e: self._do("roster", self.roster), not_found=(ExperimentGone,)
            ),
            get_definition_labels=ProviderOp("labels", lambda *_: NS(labels={})),
            get_execution_path=ProviderOp("plan", path, technical=(Boom,)),
            list_submissions=ProviderOp(
                "submissions", lambda *_: self._do("submissions", self.submissions)
            ),
            get_progress=ProviderOp("progress", progress),
            list_interactions=ProviderOp(
                "interactions",
                lambda pid, aid=None: self._do("interactions", self.records),
                technical=(StoreError,),
            ),
        )


def _load(world, profile=FULL_HISTORY, participant=PERSON):
    with read_snapshot(None, FixedClock(NOW), shared=False) as snap:
        return history.build_history(snap, world.providers(), profile, EXP, participant, "full", 7)


def _by_activity(out):
    return {o.activity_id: o for o in out.occurrences}


def test_chat_on_started_occurrences_is_shown_in_plan_order_and_text_is_exact():
    records = [_record(A2, 3), _record(A1, 2, "assistant"), _record(A1, 1)]
    world = World(records=records, submissions=[])
    out = _load(world)
    assert [o.activity_id for o in out.occurrences] == [A1, A2]
    first = out.occurrences[0]
    assert first.verification == "verified" and first.message_class == "MC-21"
    assert [m.sequence for m in first.messages] == [1, 2] and first.message_count == 2
    assert first.messages[0].content == CONTENT  # no trimming or markup handling
    assert out.integrity_warning is False and out.unmatched_messages == []
    assert out.snapshot.request_generation == 7
    assert world.calls.count("interactions") == 1 and world.calls.count("submissions") == 1


def test_a_verified_empty_group_says_only_that_nothing_is_recorded():
    out = _load(World(records=[_record(A1, 1)]))
    empty = _by_activity(out)[A2]
    assert (empty.message_class, empty.message_count, empty.messages) == ("MC-3", 0, [])
    assert empty.read_status == "succeeded" and empty.reason is None


@pytest.mark.parametrize(
    ("profile", "reads_records"),
    [(CURRENT, False), (DRAFTED, False), (FULL_HISTORY, True)],
)
def test_without_the_linkage_guarantees_every_message_is_withheld_and_never_read(
    profile, reads_records
):
    world = World(records=[_record(A1, 1), _record(STRAY, 1)])
    out = _load(world, profile)
    assert ("interactions" in world.calls) is reads_records
    if reads_records:
        assert _by_activity(out)[A1].message_class == "MC-21"
        return
    assert [o.message_class for o in out.occurrences] == ["MC-4", "MC-4"]
    assert {o.reason for o in out.occurrences} == {"guarantees_absent"}
    assert all(o.messages == [] and o.message_count is None for o in out.occurrences)
    assert out.unmatched_messages == [] and out.integrity_warning is True
    assert "MC-3" not in {o.message_class for o in out.occurrences}
    assert "submissions" not in world.calls


def test_a_message_of_another_participant_is_dropped_and_taints_the_read():
    records = [_record(A1, 1), _record(A2, 1, participant_id=OTHER, content="OTHER-TEXT")]
    out = _load(World(records=records))
    by = _by_activity(out)
    assert by[A1].message_class == "MC-21" and by[A1].message_count is None
    # The empty group cannot be told from misdirected content: no empty claim.
    assert by[A2].message_class == "MC-4" and by[A2].reason == "tainted_read"
    assert out.integrity_warning is True and "MC-22" in {m.message_class for m in out.messages}
    assert "OTHER-TEXT" not in out.model_dump_json()


def test_two_distinct_confirmations_withhold_the_conversation_as_ambiguous():
    # Repeated deliveries of one id are not ambiguous, distinct ids are (IT-12).
    repeated = _submission(A1)
    world = World(
        records=[_record(A1, 1), _record(A2, 1)],
        submissions=[repeated, repeated, _submission(A2), _submission(A2)],
    )
    by = _by_activity(_load(world))
    assert by[A1].message_class == "MC-21"
    assert by[A2].message_class == "MC-4" and by[A2].reason == "ambiguous_confirmations"
    assert by[A2].messages == []


def test_a_single_confirmation_and_no_confirmation_both_show_the_chat():
    world = World(records=[_record(A1, 1), _record(A2, 1)], submissions=[_submission(A1)])
    assert {o.message_class for o in _load(world).occurrences} == {"MC-21"}


@pytest.mark.parametrize(
    "submissions",
    [
        Boom(),
        [_submission(A1, participant_id=OTHER)],
        [_submission(A1, experiment_id=uuid.uuid4())],
    ],
    ids=["failed", "other_participant", "other_experiment"],
)
def test_a_failed_or_tainted_link_check_withholds_without_an_empty_claim(submissions):
    class Failing(World):
        def providers(self):
            base = super().providers()
            if isinstance(submissions, Exception):
                op = ProviderOp("submissions", lambda *_: self._do("submissions", submissions),
                                technical=(Boom,))  # fmt: skip
                return Providers(**{**base.__dict__, "list_submissions": op})
            return base

    world = Failing(records=[_record(A1, 1)], submissions=submissions)
    out = _load(world)
    assert {o.message_class for o in out.occurrences} == {"MC-4"}
    assert {o.reason for o in out.occurrences} == {"link_check_unavailable"}
    assert all(o.messages == [] for o in out.occurrences)
    assert out.integrity_warning is (not isinstance(submissions, Exception))
    assert "interactions" not in world.calls
    # The rest of the response is unaffected.
    assert out.participant_verified is True


def test_a_failed_history_read_is_a_failed_group_and_never_empty():
    world = World(records=StoreError())
    out = _load(world)
    assert {(o.message_class, o.read_status) for o in out.occurrences} == {("MC-2", "failed")}
    assert all(o.message_count is None and o.messages == [] for o in out.occurrences)
    sources = {s.source: s.status for s in out.sources}
    assert sources["interactions"] == "unavailable" and sources["roster"] == "current"


def test_a_message_matching_no_occurrence_is_an_unmatched_record_with_metadata_only():
    out = _load(World(records=[_record(STRAY, 2, "assistant", content="STRAY-TEXT")]))
    assert [(u.sequence, u.sender) for u in out.unmatched_messages] == [(2, "assistant")]
    dumped = out.model_dump_json()
    assert "STRAY-TEXT" not in dumped and str(STRAY) not in dumped
    assert "MC-24" in {m.message_class for m in out.messages}


def test_a_stray_message_is_withheld_when_the_question_cannot_be_decided():
    # No plan and no progress: "matches no occurrence" has no meaning.
    world = World(
        records=[_record(STRAY, 1)], plan=False, progress=NS(participant_id=OTHER, activities=())
    )
    out = _load(world)
    assert out.unmatched_messages == [] and out.integrity_warning is True


def test_an_occurrence_outside_the_plan_with_a_runtime_record_is_verified():
    world = World(records=[_record(STRAY, 1)], rows=[_row(A1, 1), _row(STRAY, 5)], plan=False)
    by = _by_activity(_load(world))
    assert by[STRAY].message_class == "MC-21" and by[STRAY].position == 5


def test_a_progress_row_outside_the_binding_is_excluded_with_the_warning():
    world = World(rows=[_row(A1, 1), _row(A2, 2, experiment_id=uuid.uuid4())], plan=False)
    out = _load(world)
    assert [o.activity_id for o in out.occurrences] == [A1] and out.integrity_warning is True


def test_membership_is_established_from_the_roster_only():
    with pytest.raises(ParticipantNotInExperiment):
        _load(World(), participant=uuid.uuid4())
    gone = World(roster=ExperimentGone())
    with pytest.raises(ExperimentNotFoundForMonitoring):
        _load(gone)
    broken = World(roster=Boom())
    broken_providers = broken.providers()
    broken.roster = None  # replaced below by a technical failure of the roster read

    def failing(_e):
        raise Boom

    roster_op = ProviderOp("roster", failing, technical=(Boom,))
    providers = Providers(**{**broken_providers.__dict__, "list_participants": roster_op})
    with read_snapshot(None, FixedClock(NOW), shared=False) as snap:
        out = history.build_history(snap, providers, FULL_HISTORY, EXP, PERSON, "full")
    assert out.participant_verified is False and out.occurrences is None
    assert out.unmatched_messages == [] and "interactions" not in broken.calls


LINKAGE_ONLY = ContractProfile(
    "linkage_only", DRAFTED.capabilities | {Capability.LINKAGE_GUARANTEES}
)


def _unanswered(out, activity_id):
    return [m.sequence for m in _by_activity(out)[activity_id].messages if m.unanswered]


def test_under_the_pairing_guarantee_a_participant_message_without_an_answer_is_flagged():
    records = [
        _record(A1, 1),
        _record(A1, 2, "assistant"),
        _record(A1, 3),  # last message: no answer recorded
        _record(A2, 4),
        _record(A2, 5),  # followed by another participant message, not an answer
        _record(A2, 6, "assistant"),
    ]
    out = _load(World(records=records))
    assert _unanswered(out, A1) == [3]
    assert _unanswered(out, A2) == [4]
    # The unanswered message is preserved with its exact content (16.9).
    assert [m.content for m in _by_activity(out)[A1].messages] == [CONTENT] * 3


def test_without_the_pairing_guarantee_no_missing_response_is_stated():
    out = _load(World(records=[_record(A1, 1), _record(A1, 2)]), LINKAGE_ONLY)
    assert _unanswered(out, A1) == []
    assert [m.sequence for m in _by_activity(out)[A1].messages] == [1, 2]


def test_a_failed_read_is_distinct_from_a_missing_reply():
    failed = _load(World(records=StoreError()))
    group = _by_activity(failed)[A1]
    assert group.message_class == "MC-2" and group.messages == []
    replied = _load(World(records=[_record(A1, 1), _record(A1, 2, "assistant")]))
    assert _unanswered(replied, A1) == [] and _by_activity(replied)[A1].message_class == "MC-21"
