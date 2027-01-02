"""Runtime participant flow and the public cross-module functions."""

import contextlib
import importlib
import logging
from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.core.ids import EntityId, new_id
from app.modules.runtime.errors import ActivityNotFound, NotAssigned
from app.modules.runtime.gateways import (
    ExecutionPath,
    ExperimentsGateway,
    LockedAssignment,
    NoAssignment,
    ParticipantNotFound,
    ParticipantsGateway,
)
from app.modules.runtime.idempotency import (
    SubmissionOutcome,
    classify_submission,
    content_sha256,
)
from app.modules.runtime.lifecycle import NON_COMPLETED_TERMINAL_STATES, transition
from app.modules.runtime.models import (
    ActivityProgress,
    Participation,
    Submission,
    SubmissionInterruption,
)
from app.modules.runtime.schemas import (
    ActivityContext,
    ActivityPayload,
    EntryResponse,
    Measurement,
    Progress,
    ProgressActivity,
    SessionStage,
    SessionState,
    SubmissionConfirmation,
    SubmissionRecord,
)

logger = logging.getLogger(__name__)

_STAGE_BY_CANDIDATE_STATE: dict[str, SessionStage] = {
    "not_started": "ready_to_start",
    "in_progress": "in_progress",
}


class StartUnavailable(Exception):
    """The first start could not complete and started nothing (HTTP 503). Whether the
    assignment is locked is only guaranteed when the lock was acknowledged."""


class ActivityChanged(Exception):
    """The request addressed an activity that is not the current one, or nothing can be
    started (HTTP 409). Carries the session state to return, and no content."""

    def __init__(self, session: SessionState) -> None:
        super().__init__("activity_changed")
        self.session = session


class ActivityNotOnPath(Exception):
    """`expected_activity_id` is not an activity of the participant's path (HTTP 403)."""


class ContentUnavailable(Exception):
    """The task content could not be delivered. Nothing was started or changed (HTTP 503)."""


class IdempotencyKeyReuse(Exception):
    """The key of the confirmed submission was reused with different text (HTTP 409)."""


class AlreadySubmitted(Exception):
    """The activity already has a confirmed submission under another key (HTTP 409)."""


class SubmissionOutcomeUnknown(Exception):
    """The confirmation failed and the verification could not resolve it. Whether it persisted
    is not claimed (HTTP 503); a retry with the same key and text is classified under the row
    lock."""


class SubmissionNotConfirmed(Exception):
    """Definitively not confirmed: after a successful rollback, or after a verification that
    held the activity row lock and found nothing (HTTP 503, retry allowed)."""


class ActivityClosed(Exception):
    """A submission for an activity in a non-completed terminal state (HTTP 409, A5). Nothing
    was confirmed and the state is unchanged. `output_retained` is true only after the write
    of the received text succeeded (7.13)."""

    def __init__(self, output_retained: bool) -> None:
        super().__init__("activity_closed")
        self.output_retained = output_retained


# Runtime's own presentation mapping: a capability check, not business validation.
# It lists what the participant view can render (`contentPresentation.ts` in the frontend).
SUPPORTED_CONTENT = frozenset({("plain_text", 1), ("mobile_plan", 1)})


class RuntimeService:
    """The participant flow over injected collaborators (design, Injected collaborators).

    Tests and the period before the providers exist pass contract-conforming fakes as the
    gateways. The real `participants` and `experiments` functions are wired in at the
    Minimum V1 integration checkpoint.
    """

    def __init__(
        self,
        db: Session,
        clock: Clock,
        participants: ParticipantsGateway,
        experiments: ExperimentsGateway,
        release_scope: str = "minimum",
        verification_lock_timeout_ms: int = 2000,
    ) -> None:
        self.release_scope = release_scope
        self.verification_lock_timeout_ms = verification_lock_timeout_ms
        self.db = db
        self.clock = clock
        self.participants = participants
        self.experiments = experiments

    def enter(self, participant_code: str) -> EntryResponse:
        """Participant flow step 1. Requests no lock and writes nothing (Requirement 1.10).

        `UnknownParticipantCode` and `NoAssignment` propagate, so no credential is returned
        for them. The entry result's `definition_ref` is not kept, because a reassignment may
        still change it before the lock.
        """
        entry = self.participants.resolve_entry(self.db, participant_code)
        return EntryResponse(
            credential=entry.credential, session=self.session_state(entry.participant_id)
        )

    def session_state(self, participant_id: EntityId) -> SessionState:
        """The position derived from persisted states only, never from client input."""
        participation = self.db.scalar(
            select(Participation).where(Participation.participant_id == participant_id)
        )
        if participation is None:
            # The bootstrap state: the only state with `ready_to_start` and no activity id.
            return SessionState(stage="ready_to_start")
        activities = self.db.scalars(
            select(ActivityProgress)
            .where(ActivityProgress.participation_id == participation.id)
            .order_by(ActivityProgress.position)
        ).all()
        total = len(activities)
        # Finished only from the stored value, never from a count of submissions (2.12).
        if participation.session_finished_at is not None:
            return SessionState(stage="finished", total=total)
        candidate = next((a for a in activities if a.state != "completed"), None)
        if candidate is None:
            # Every activity completed without a finish value cannot be committed by the
            # submit sequence; nothing is startable, so it is reported as blocked.
            return SessionState(stage="blocked", total=total)
        return SessionState(
            stage=_STAGE_BY_CANDIDATE_STATE.get(candidate.state, "blocked"),
            current_activity_id=candidate.activity_id,
            position=candidate.position,
            total=total,
            activity_state=candidate.state,
        )

    def first_start(self, participant_id: EntityId) -> Participation:
        """Start sequence steps 1 to 2: lock, load the path, create the rows.

        Returns the existing participation when there is one, without calling the lock again.
        The lock is called with no local row lock held, and every value stored comes from its
        result, never from the entry result. `NoAssignment` propagates.
        """
        existing = self._participation(participant_id)
        if existing is not None:
            return existing
        try:
            locked = self.participants.lock_assignment(participant_id)
        except NoAssignment:
            raise
        except Exception as exc:
            # The outcome is unknown: the lock may or may not have committed. This includes
            # `ParticipantNotFound`, which the design maps to 503 like any other lock failure.
            raise StartUnavailable from exc
        path = self._load_path(locked)
        try:
            return self._create_rows(participant_id, locked, path)
        except IntegrityError:
            # A concurrent first call won the unique participant index.
            self.db.rollback()
            existing = self._participation(participant_id)
            if existing is None:
                raise
            return existing

    def start_current(
        self, participant_id: EntityId, expected_activity_id: EntityId | None
    ) -> ActivityPayload:
        """Start sequence steps 3 to 6: start the current activity or resume it.

        The candidate comes from persisted state only, and `expected_activity_id` is validated
        and never trusted. Content is fetched under the activity row lock and before the
        transition, so a content failure starts nothing.
        """
        participation = self._participation(participant_id)
        if participation is None:
            if expected_activity_id is not None:
                # No id could have been issued before the first start.
                raise ActivityChanged(self.session_state(participant_id))
            participation = self.first_start(participant_id)
        activities = list(
            self.db.scalars(
                select(ActivityProgress)
                .where(ActivityProgress.participation_id == participation.id)
                .order_by(ActivityProgress.position)
            )
        )
        candidate = next((a for a in activities if a.state != "completed"), None)
        if (
            participation.session_finished_at is not None
            or candidate is None
            or candidate.state not in ("not_started", "in_progress")
        ):
            raise ActivityChanged(self.session_state(participant_id))
        if expected_activity_id is None:
            if candidate.position != 1:
                raise ActivityChanged(self.session_state(participant_id))
        elif expected_activity_id != candidate.activity_id:
            if all(a.activity_id != expected_activity_id for a in activities):
                raise ActivityNotOnPath
            raise ActivityChanged(self.session_state(participant_id))
        total = len(activities)
        candidate_id = candidate.id
        definition_ref = participation.definition_ref
        # End the read snapshot before waiting on the row lock.
        self.db.commit()
        row = self.db.scalar(
            select(ActivityProgress)
            .where(ActivityProgress.id == candidate_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        assert row is not None
        if row.state not in ("not_started", "in_progress"):
            # Completed while this request waited. It was addressed to that activity, so it
            # must not start the next one.
            self.db.rollback()
            raise ActivityChanged(self.session_state(participant_id))
        try:
            content = self.experiments.get_task_variant_content(
                self.db, row.task_variant_id, definition_ref
            )
            if (content.content.task_type, content.content.schema_version) not in SUPPORTED_CONTENT:
                raise ContentUnavailable
        except Exception as exc:
            self.db.rollback()
            # Logged by class only: the failure text may carry research content.
            logger.error("task content unavailable: %s", type(exc).__name__)
            raise ContentUnavailable from None
        if row.state == "not_started":
            transition(row, "in_progress", self.clock.now())
        # The stored row decides. Minimum V1 leaves the field unset, so it is not serialized.
        condition = (
            {"ai_access_allowed": row.ai_access_allowed} if self.release_scope == "full" else {}
        )
        payload = ActivityPayload(
            activity_id=row.activity_id,
            position=row.position,
            total=total,
            instructions=content.instructions,
            scenario=content.scenario,
            # Providers return their own typed content model, so it is passed as plain data.
            content=content.content.model_dump(exclude_none=True),  # type: ignore[arg-type]
            **condition,
        )
        self.db.commit()
        return payload

    def _participation(self, participant_id: EntityId) -> Participation | None:
        return self.db.scalar(
            select(Participation).where(Participation.participant_id == participant_id)
        )

    def _load_path(self, locked: LockedAssignment) -> ExecutionPath:
        # The lock is acknowledged here, so any failure leaves it in place.
        try:
            path = self.experiments.get_execution_path(
                self.db, locked.assigned_path_id, locked.definition_ref
            )
        except Exception as exc:
            raise StartUnavailable from exc
        if not path.activities or path.experiment_id != locked.experiment_id:
            raise StartUnavailable
        return path

    def _create_rows(
        self, participant_id: EntityId, locked: LockedAssignment, path: ExecutionPath
    ) -> Participation:
        participation = Participation(
            participant_id=participant_id,
            experiment_id=locked.experiment_id,
            path_id=locked.assigned_path_id,
            definition_ref=locked.definition_ref,
            locked_at=locked.locked_at,
        )
        self.db.add(participation)
        self.db.flush()
        for activity in path.activities:
            self.db.add(
                ActivityProgress(
                    participation_id=participation.id,
                    activity_id=activity.activity_id,
                    position=activity.position,
                    task_id=activity.task_id,
                    task_variant_id=activity.task_variant_id,
                    condition_id=activity.condition_id,
                    ai_access_allowed=activity.ai_access_allowed,
                    state="not_started",
                )
            )
        self.db.commit()
        return participation

    def submit(
        self,
        participant_id: EntityId,
        activity_id: EntityId,
        idempotency_key: EntityId,
        raw_output: str,
        received_at: datetime,
    ) -> SubmissionConfirmation:
        """Submit sequence steps 2 to 4 and 8: check the path, lock the activity and classify.

        `received_at` is the end-boundary candidate captured by the route before anything
        else (PA-8). A request that classifies as a confirmation is confirmed by `_confirm` in
        one transaction under the row lock, and a failure there is resolved by step 7. A
        replay returns the original confirmation. Every other outcome writes nothing.
        """
        request_hash = content_sha256(raw_output)
        participation = self._participation(participant_id)
        row_id = None
        if participation is not None:
            row_id = self.db.scalar(
                select(ActivityProgress.id).where(
                    ActivityProgress.participation_id == participation.id,
                    ActivityProgress.activity_id == activity_id,
                )
            )
        if row_id is None:
            raise ActivityNotOnPath
        # End the read snapshot before waiting on the row lock (step 3).
        self.db.commit()
        row = self.db.scalar(
            select(ActivityProgress)
            .where(ActivityProgress.id == row_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        assert row is not None
        stored = self.db.scalar(select(Submission).where(Submission.activity_progress_id == row.id))
        outcome = classify_submission(
            row.state,
            stored.idempotency_key if stored else None,
            stored.content_sha256 if stored else None,
            idempotency_key,
            request_hash,
        )
        if outcome is SubmissionOutcome.CONFIRM:
            return self._confirm(
                participant_id, row, idempotency_key, request_hash, raw_output, received_at
            )
        confirmation = None
        if outcome is SubmissionOutcome.REPLAY:
            assert stored is not None
            confirmation = SubmissionConfirmation(
                submission_id=stored.submission_id, activity_id=row.activity_id
            )
        # Nothing is written, so the lock is released at once.
        self.db.rollback()
        if confirmation is not None:
            return confirmation
        if outcome is SubmissionOutcome.KEY_REUSE:
            raise IdempotencyKeyReuse
        if outcome is SubmissionOutcome.ALREADY_SUBMITTED:
            raise AlreadySubmitted
        if outcome is SubmissionOutcome.CLOSED:
            # Rejected first; the retention attempt cannot turn into a confirmation (7.17).
            raise ActivityClosed(self.retain_output(row_id, raw_output, received_at))
        if outcome is SubmissionOutcome.NOT_CURRENT:
            raise ActivityChanged(self.session_state(participant_id))
        raise AssertionError(f"unhandled submission outcome {outcome}")

    def retain_output(self, row_id: EntityId, raw_output: str, received_at: datetime) -> bool:
        """Retain output received for an activity that ended `timed_out`, `incomplete` or
        `failed` (7.6, 7.12, 7.13, 7.18, 7.19), in its own transaction under the row lock.

        The text goes to the activity's `partial_output` columns, separate from confirmed
        submissions. It never creates a submission, never changes the state and, because only
        a non-completed terminal activity is written, never touches an activity that has a
        confirmed submission. The columns are a provisional placeholder that keeps only the
        latest text (PA-10). That is not claimed to satisfy the retention obligation, which
        `runtime-results-access.md` does not narrow to the latest version (A6). Returns True
        only after the write committed; a failure is logged without research content.
        """
        try:
            row = self.db.scalar(
                select(ActivityProgress)
                .where(ActivityProgress.id == row_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if row is None or row.state not in NON_COMPLETED_TERMINAL_STATES:
                self.db.rollback()
                return False
            row.partial_output = raw_output
            row.partial_output_received_at = received_at
            self.db.commit()
        except Exception as exc:
            logger.error("retained output not written: %s", type(exc).__name__)
            try:
                self.db.rollback()
            except Exception:
                logger.error("rollback after failed retained output write failed")
            return False
        return True

    def _confirm(
        self,
        participant_id: EntityId,
        row: ActivityProgress,
        idempotency_key: EntityId,
        request_hash: str,
        raw_output: str,
        received_at: datetime,
    ) -> SubmissionConfirmation:
        """Submit sequence step 4: one transaction under the activity row lock, committed once.

        A failure before the commit call followed by a successful rollback is a known
        non-confirmation. A lost connection, a commit that raised or a rollback that could not
        be confirmed is resolved by `_verify_outcome` (step 7).
        """
        submission_id = new_id()
        row_id = row.id
        activity_id = row.activity_id
        try:
            # The participant identity comes from this locked row, never from the request.
            participation = self.db.scalar(
                select(Participation)
                .where(Participation.id == row.participation_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            assert participation is not None
            self._insert_submission(
                submission_id,
                participation,
                row,
                idempotency_key,
                request_hash,
                raw_output,
                received_at,
            )
            self._complete_activity(row, received_at)
            self._finish_session_if_last(participation, row)
        except Exception as exc:
            # Logged by class only: the failure text may carry research content.
            logger.error("submission confirmation failed: %s", type(exc).__name__)
            connection_lost = isinstance(exc, DBAPIError) and exc.connection_invalidated
            if connection_lost or not self._rolled_back():
                return self._verify_outcome(
                    participant_id, row_id, activity_id, idempotency_key, request_hash, received_at
                )
            self._record_interruption(self.db, row_id, received_at)
            raise SubmissionNotConfirmed from None
        try:
            self.db.commit()
        except Exception as exc:
            logger.error("submission commit failed: %s", type(exc).__name__)
            # The commit may have taken effect, so the rollback result decides nothing.
            self._rolled_back()
            return self._verify_outcome(
                participant_id, row_id, activity_id, idempotency_key, request_hash, received_at
            )
        return SubmissionConfirmation(submission_id=submission_id, activity_id=activity_id)

    def _rolled_back(self) -> bool:
        try:
            self.db.rollback()
        except Exception as exc:
            logger.error("rollback after failed confirmation failed: %s", type(exc).__name__)
            return False
        return True

    def _verify_outcome(
        self,
        participant_id: EntityId,
        row_id: EntityId,
        activity_id: EntityId,
        idempotency_key: EntityId,
        request_hash: str,
        received_at: datetime,
    ) -> SubmissionConfirmation:
        """Submit sequence step 7 (DA-2): resolve an uncertain confirmation under the row lock.

        The original transaction keeps the row lock until it resolves, so the lock is granted
        only after its outcome is final. A plain read could miss a submission that commits
        later, so nothing is concluded without the lock. An ungranted lock or any failure is
        an unknown outcome and records nothing.
        """
        try:
            with Session(bind=self.db.get_bind().engine) as db:
                db.execute(
                    text("SELECT set_config('lock_timeout', :timeout, true)"),
                    {"timeout": f"{self.verification_lock_timeout_ms}ms"},
                )
                state = db.scalar(
                    select(ActivityProgress.state)
                    .where(ActivityProgress.id == row_id)
                    .with_for_update()
                )
                # A separate statement under the held lock sees everything committed so far.
                stored = db.execute(
                    select(
                        Submission.submission_id,
                        Submission.idempotency_key,
                        Submission.content_sha256,
                    ).where(
                        Submission.activity_progress_id == row_id,
                        Submission.participant_id == participant_id,
                        Submission.activity_id == activity_id,
                    )
                ).one_or_none()
                # Releases the lock; the lookup is all it was held for.
                db.rollback()
                if stored is None and state == "in_progress":
                    self._record_interruption(db, row_id, received_at)
                    raise SubmissionNotConfirmed
        except SubmissionNotConfirmed:
            raise
        except Exception as exc:
            logger.error("submission verification failed: %s", type(exc).__name__)
            raise SubmissionOutcomeUnknown from None
        if stored is None or state != "completed":
            raise SubmissionOutcomeUnknown
        outcome = classify_submission(
            state, stored.idempotency_key, stored.content_sha256, idempotency_key, request_hash
        )
        if outcome is SubmissionOutcome.REPLAY:
            return SubmissionConfirmation(
                submission_id=stored.submission_id, activity_id=activity_id
            )
        if outcome is SubmissionOutcome.KEY_REUSE:
            raise IdempotencyKeyReuse
        raise AlreadySubmitted

    def _record_interruption(self, db: Session, row_id: EntityId, received_at: datetime) -> None:
        """Best effort, in its own transaction, and never with answer content (3.23, PA-9)."""
        try:
            db.add(
                SubmissionInterruption(
                    activity_progress_id=row_id,
                    attempt_received_at=received_at,
                    created_at=self.clock.now(),
                )
            )
            db.commit()
        except Exception as exc:
            logger.error("interruption record not written: %s", type(exc).__name__)
            try:
                db.rollback()
            except Exception:
                logger.error("rollback after failed interruption record failed")

    def _insert_submission(
        self,
        submission_id: EntityId,
        participation: Participation,
        row: ActivityProgress,
        idempotency_key: EntityId,
        request_hash: str,
        raw_output: str,
        received_at: datetime,
    ) -> None:
        self.db.add(
            Submission(
                submission_id=submission_id,
                activity_progress_id=row.id,
                participant_id=participation.participant_id,
                activity_id=row.activity_id,
                raw_output=raw_output,
                submitted_at=received_at,
                idempotency_key=idempotency_key,
                content_sha256=request_hash,
            )
        )
        self.db.flush()

    def _complete_activity(self, row: ActivityProgress, received_at: datetime) -> None:
        # The duration runs from the first start, so any earlier failed interval is included.
        transition(row, "completed", received_at)
        self.db.flush()

    def _finish_session_if_last(self, participation: Participation, row: ActivityProgress) -> None:
        remaining = self.db.scalar(
            select(func.count())
            .select_from(ActivityProgress)
            .where(
                ActivityProgress.participation_id == participation.id,
                ActivityProgress.id != row.id,
                ActivityProgress.state != "completed",
            )
        )
        if remaining == 0:
            participation.session_finished_at = self.clock.now()


# Public cross-module functions (design, Cross-module service functions). Each takes the
# caller's `Session` first and never commits, rolls back or closes it.


def list_submissions(
    db: Session,
    experiment_id: EntityId | None = None,
    participant_id: EntityId | None = None,
) -> list[SubmissionRecord]:
    """Confirmed submissions for `monitoring` (`runtime-results-access.md`), read-only.

    A `submission` row exists only for a confirmed submission, so partial output and
    non-confirmed states never appear. An empty list also stands for ids Runtime does not
    hold; the caller verifies existence through the owner module.
    """
    query = (
        select(Submission, ActivityProgress, Participation)
        .join(ActivityProgress, ActivityProgress.id == Submission.activity_progress_id)
        .join(Participation, Participation.id == ActivityProgress.participation_id)
        .order_by(Submission.submitted_at, Submission.submission_id)
    )
    if experiment_id is not None:
        query = query.where(Participation.experiment_id == experiment_id)
    if participant_id is not None:
        query = query.where(Submission.participant_id == participant_id)
    return [
        SubmissionRecord(
            experiment_id=participation.experiment_id,
            path_id=participation.path_id,
            definition_ref=participation.definition_ref,
            task_variant_id=row.task_variant_id,
            condition_id=row.condition_id,
            participant_id=submission.participant_id,
            activity_id=submission.activity_id,
            submission_id=submission.submission_id,
            submitted_at=submission.submitted_at,
            # Stored at confirmation and never recomputed here.
            duration_ms=row.duration_ms,
            raw_output=submission.raw_output,
        )
        for submission, row, participation in db.execute(query)
    ]


def get_progress(
    db: Session,
    participant_id: EntityId,
    participants: ParticipantsGateway | None = None,
) -> Progress:
    """Started activities and the finish value for `monitoring` (`runtime-results-access.md`),
    read-only. Provisional shape of B1, B2 and B8, pending joint approval (XD-4).

    The known-participant check runs before any Runtime table is read. An assignment or
    `NoAssignment` means known, `ParticipantNotFound` and any technical failure propagate, so a
    failed check is never an empty result. Interruption records are never read.
    """
    gateway = participants if participants is not None else _participants_provider()
    with contextlib.suppress(NoAssignment):
        gateway.get_assignment(db, participant_id)
    participation = db.scalar(
        select(Participation).where(Participation.participant_id == participant_id)
    )
    if participation is None:
        return Progress(participant_id=participant_id, activities=())
    # Not-started rows are a plan copy, never experienced configuration (B8).
    rows = db.scalars(
        select(ActivityProgress)
        .where(
            ActivityProgress.participation_id == participation.id,
            ActivityProgress.state != "not_started",
        )
        .order_by(ActivityProgress.position)
    )
    return Progress(
        participant_id=participant_id,
        activities=tuple(_progress_activity(participation, row) for row in rows),
        session_finished_at=participation.session_finished_at,
    )


def get_activity_context(
    db: Session,
    participant_id: EntityId,
    activity_id: EntityId,
    participants: ParticipantsGateway | None = None,
    experiments: ExperimentsGateway | None = None,
) -> ActivityContext:
    """Assigned AI access and activity state for `ai_interaction` (`runtime-activity-context.md`),
    Full V1 only and read-only (9.1 to 9.10).

    Both values come from committed state at the time of this read, which is the authorization
    decision point (XD-8). Columns are selected rather than ORM objects, so a row the caller's
    session loaded earlier cannot hide a commit. With no participation row the locked assignment
    and path decide, and nothing is created. Failures other than the named outcomes propagate.
    """
    participation_id = db.scalar(
        select(Participation.id).where(Participation.participant_id == participant_id)
    )
    if participation_id is None:
        return _context_before_rows(db, participant_id, activity_id, participants, experiments)
    stored = db.execute(
        select(ActivityProgress.ai_access_allowed, ActivityProgress.state).where(
            ActivityProgress.participation_id == participation_id,
            ActivityProgress.activity_id == activity_id,
        )
    ).one_or_none()
    if stored is None:
        raise ActivityNotFound
    return ActivityContext(
        ai_access_allowed=stored.ai_access_allowed, activity_active=stored.state == "in_progress"
    )


def _context_before_rows(
    db: Session,
    participant_id: EntityId,
    activity_id: EntityId,
    participants: ParticipantsGateway | None,
    experiments: ExperimentsGateway | None,
) -> ActivityContext:
    # The rows exist only after the first start loaded the path, so a missing row is not by
    # itself a missing lock (9.6, 9.7).
    gateway = participants if participants is not None else _participants_provider()
    try:
        assignment = gateway.get_assignment(db, participant_id)
    except (NoAssignment, ParticipantNotFound):
        raise NotAssigned from None
    if not assignment.locked:
        raise NotAssigned
    definitions = experiments if experiments is not None else _experiments_provider()
    path = definitions.get_execution_path(
        db, assignment.assigned_path_id, assignment.definition_ref
    )
    entry = next((a for a in path.activities if a.activity_id == activity_id), None)
    if entry is None:
        raise ActivityNotFound
    # Not started yet, so never active.
    return ActivityContext(ai_access_allowed=entry.ai_access_allowed, activity_active=False)


def _participants_provider() -> ParticipantsGateway:
    # Resolved at call time, like the router's dependency, because `router` imports this module.
    return importlib.import_module("app.modules.participants.service")  # type: ignore[return-value]


def _experiments_provider() -> ExperimentsGateway:
    return importlib.import_module("app.modules.experiments.service")  # type: ignore[return-value]


def _progress_activity(participation: Participation, row: ActivityProgress) -> ProgressActivity:
    """One started row with the measurement indicator derived at read time (B2)."""
    assert row.started_at is not None
    ended_at, duration_ms = row.ended_at, row.duration_ms
    if row.state == "in_progress":
        measurement = Measurement(status="in_progress")
        ended_at = duration_ms = None
    elif ended_at is not None and duration_ms is not None:
        # Stored values are returned as they are, so a zero duration stays a value.
        measurement = Measurement(status="measured")
    else:
        # The end was not determined reliably, so neither end value is reported. V1 stores no
        # documented cause, so none is given.
        measurement = Measurement(status="unavailable")
        ended_at = duration_ms = None
    return ProgressActivity(
        activity_id=row.activity_id,
        position=row.position,
        experiment_id=participation.experiment_id,
        path_id=participation.path_id,
        definition_ref=participation.definition_ref,
        task_variant_id=row.task_variant_id,
        condition_id=row.condition_id,
        state=row.state,  # type: ignore[arg-type]
        started_at=row.started_at,
        ended_at=ended_at,
        duration_ms=duration_ms,
        measurement=measurement,
        partial_output=row.partial_output,
    )
