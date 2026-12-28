"""Pure status summary over classified roster rows (Spec 05 design, "Participation state
precedence" and "Status cards"). The counts are made from the same `Classification` objects as the
rows, so a row and the summary of one refresh agree. No total, rate, target or percentage exists.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.modules.monitoring.classification import Classification, ParticipationState


@dataclass(frozen=True)
class StatusSummary:
    """`counts` is None when the roster is unavailable: unavailable is never rendered as zero."""

    counts: dict[ParticipationState, int] | None
    # False when any source was partial. The counts are then shown as incomplete coverage.
    coverage_complete: bool

    @property
    def available(self) -> bool:
        return self.counts is not None


def summarize(
    classifications: Sequence[Classification] | None,
    *,
    roster_known_empty: bool = False,
    partial_sources: bool = False,
) -> StatusSummary:
    """`classifications` is None when the roster read failed and no earlier success exists.
    An empty roster without a known-empty signal is unverified and gives no counts."""
    if classifications is None or (not classifications and not roster_known_empty):
        return StatusSummary(None, coverage_complete=False)
    counts = dict.fromkeys(ParticipationState, 0)
    for c in classifications:  # each participant is counted exactly once
        counts[c.state] += 1
    return StatusSummary(counts, coverage_complete=not partial_sources)
