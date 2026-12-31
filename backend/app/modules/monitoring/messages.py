"""Message classes of the Researcher Interface (Spec 05 design, "Hebrew message examples").
The server sends only the class code. The Hebrew wording belongs to the frontend, so a response
carries no sentence, no identifier of a failure and no research content in a message (21.4, 21.5).
"""

from typing import Literal

from app.modules.monitoring.classification import Classification, ParticipationState

MessageClass = Literal[
    "MC-1",
    "MC-2",
    "MC-3",
    "MC-4",
    "MC-5",
    "MC-7",
    "MC-8",
    "MC-9",
    "MC-10",
    "MC-11",
    "MC-12",
    "MC-13",
    "MC-18",
    "MC-19",
    "MC-21",
    "MC-22",
    "MC-23",
    "MC-24",
]

MISSING_FINISH = "participation_end_reported_by_runtime"


def state_class(c: Classification) -> MessageClass | None:
    """Only an unknown state carries a message. MC-19 states that every planned activity has a
    confirmed submission, so it needs those submissions from successful reads and the finish value
    as the only missing evidence. Anything else is MC-8."""
    if c.state is not ParticipationState.UNKNOWN:
        return None
    only_finish = c.missing == (MISSING_FINISH,) and not c.conflicts
    return "MC-19" if only_finish and c.all_planned_confirmed else "MC-8"


def source_unavailable_class(source: str) -> MessageClass:
    return "MC-9" if source == "plan" else "MC-7"
