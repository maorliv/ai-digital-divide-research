"""Pure path rules R1 to R5 (design, "Path rules").

Runs over an in-memory snapshot and does no queries. `assignable` is defined as an empty
report, so the report and the eligibility cannot disagree.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.core.ids import EntityId
from app.modules.experiments.task_types import TASK_TYPES

PATH_HAS_NO_ACTIVITIES = "PATH_HAS_NO_ACTIVITIES"
REFERENCE_INVALID = "REFERENCE_INVALID"
ACTIVITY_VARIANT_NOT_SELECTED = "ACTIVITY_VARIANT_NOT_SELECTED"
ACTIVITY_CONDITION_NOT_SELECTED = "ACTIVITY_CONDITION_NOT_SELECTED"
VARIANT_CONTENT_INCOMPLETE = "VARIANT_CONTENT_INCOMPLETE"

# Fixed precedence of reason codes (criterion 9.4), highest first.
CODE_PRECEDENCE = (
    PATH_HAS_NO_ACTIVITIES,
    REFERENCE_INVALID,
    ACTIVITY_VARIANT_NOT_SELECTED,
    ACTIVITY_CONDITION_NOT_SELECTED,
    VARIANT_CONTENT_INCOMPLETE,
)
_RANK = {code: rank for rank, code in enumerate(CODE_PRECEDENCE)}


@dataclass(frozen=True)
class VariantSnapshot:
    id: EntityId
    task_type: str
    instructions: str
    scenario: str | None
    content: Mapping[str, Any]


@dataclass(frozen=True)
class ActivitySnapshot:
    id: EntityId
    position: int
    task_variant_id: EntityId | None
    condition_id: EntityId | None


@dataclass(frozen=True)
class PathSnapshot:
    id: EntityId
    activities: Sequence[ActivitySnapshot]


@dataclass(frozen=True)
class DefinitionSnapshot:
    """The experiment's variants, condition ids and paths, as accepted by one consistent read."""

    variants: Mapping[EntityId, VariantSnapshot]
    condition_ids: frozenset[EntityId]
    paths: Mapping[EntityId, PathSnapshot]


@dataclass(frozen=True)
class PathIssue:
    code: str
    activity_id: EntityId | None = None
    position: int | None = None


def variant_is_complete(variant: VariantSnapshot) -> bool:
    spec = TASK_TYPES.get(variant.task_type)
    if spec is None:
        return False
    try:
        content = spec.content_model.model_validate(variant.content)
    except ValueError:
        return False
    return not spec.missing_fields(variant.instructions, variant.scenario, content)


def evaluate_path(snapshot: DefinitionSnapshot, path_id: EntityId) -> list[PathIssue]:
    """Return the validation report of one path, ordered by position then code precedence."""
    path = snapshot.paths[path_id]
    if not path.activities:
        return [PathIssue(PATH_HAS_NO_ACTIVITIES)]

    issues: list[PathIssue] = []
    for activity in path.activities:
        codes: list[str] = []
        variant = None
        if activity.task_variant_id is None:
            codes.append(ACTIVITY_VARIANT_NOT_SELECTED)
        else:
            variant = snapshot.variants.get(activity.task_variant_id)
            if variant is None:
                codes.append(REFERENCE_INVALID)
        if activity.condition_id is None:
            codes.append(ACTIVITY_CONDITION_NOT_SELECTED)
        elif activity.condition_id not in snapshot.condition_ids:
            codes.append(REFERENCE_INVALID)
        if variant is not None and not variant_is_complete(variant):
            codes.append(VARIANT_CONTENT_INCOMPLETE)
        for code in sorted(set(codes), key=_RANK.__getitem__):
            issues.append(PathIssue(code, activity.id, activity.position))
    issues.sort(key=lambda i: (i.position, _RANK[i.code]))
    return issues


def is_assignable(issues: Sequence[PathIssue]) -> bool:
    return not issues


def reason_code(issues: Sequence[PathIssue]) -> str | None:
    """The single reason code by fixed precedence, or None for an assignable path."""
    return min((i.code for i in issues), key=_RANK.__getitem__, default=None)
