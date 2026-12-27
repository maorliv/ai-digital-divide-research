"""The activity lifecycle (Spec 03 design, Activity lifecycle; A3, A4, AD-1, PD-1).

`transition()` owns every state change of an activity. Only `not_started` to `in_progress`
and `in_progress` to `completed` are reachable from the participant flow. The functions for
`failed`, `incomplete` and `timed_out` exist so that the terminal states are safe to reach
later, and V1 code never calls them: there is no scheduler, no time-limit enforcement (AD-1)
and no abandonment detection (PD-1). A V2 trigger calls them without a schema change.
"""

from datetime import datetime, timedelta

from app.modules.runtime.models import ActivityProgress

NON_COMPLETED_TERMINAL_STATES = frozenset({"timed_out", "incomplete", "failed"})

# A terminal state is never left, and every terminal state follows a recorded start, so a
# failure before the start is rejected rather than given a fabricated `started_at` (3.7, 7.15).
ALLOWED_TRANSITIONS = frozenset(
    {
        ("not_started", "in_progress"),
        ("in_progress", "completed"),
        ("in_progress", "failed"),
        ("in_progress", "incomplete"),
        ("in_progress", "timed_out"),
    }
)

# Functions that no V1 code path may call; a static test enforces it.
DORMANT_TRANSITIONS = ("fail_activity", "mark_incomplete", "time_out")


class TransitionNotAllowed(Exception):
    """The pair is not an allowed transition. Nothing on the row was changed."""

    def __init__(self, current: str, target: str) -> None:
        super().__init__(f"{current} -> {target}")
        self.current = current
        self.target = target


def transition(row: ActivityProgress, target: str, at: datetime | None) -> None:
    """Apply one allowed state change to the row, with its timing obligations.

    `at` is the server-side time of the event. A start records it as `started_at`. An end
    records it as `ended_at` with `duration_ms` in whole milliseconds from `started_at`, so
    AI waiting time and earlier failed intervals are included. For a non-completed terminal
    state `at` is None when the event time is not reliably determinable, and both end values
    then stay absent (3.2, 3.14, 3.25). Never creates a submission.
    """
    if (row.state, target) not in ALLOWED_TRANSITIONS:
        raise TransitionNotAllowed(row.state, target)
    if target == "in_progress":
        if at is None:
            raise ValueError("a start requires its server-side timestamp")
        row.started_at = at
    elif at is not None:
        assert row.started_at is not None
        row.ended_at = at
        row.duration_ms = (at - row.started_at) // timedelta(milliseconds=1)
    elif target == "completed":
        raise ValueError("a confirmation requires its end timestamp (3.15)")
    row.state = target


def fail_activity(row: ActivityProgress, interrupted_at: datetime | None) -> None:
    """Terminal technical failure (3.6, 7.3, 7.4). Dormant in V1: the boundary between a
    recoverable and a terminal failure is open (C2), so every V1 failure is recoverable."""
    transition(row, "failed", interrupted_at)


def mark_incomplete(row: ActivityProgress, ended_at: datetime | None) -> None:
    """The participant ceased before completing (7.5). Dormant in V1: no abandonment detection
    exists (PD-1), and a refresh, closure or disconnection never calls this (7.14)."""
    transition(row, "incomplete", ended_at)


def time_out(row: ActivityProgress, timed_out_at: datetime | None) -> None:
    """Server-determined timeout after the start (3.8, 7.2, 7.15). Dormant in V1: time-limit
    enforcement is deferred to V2 (AD-1, 3.13)."""
    transition(row, "timed_out", timed_out_at)
