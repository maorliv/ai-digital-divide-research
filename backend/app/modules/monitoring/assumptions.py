"""Contract capability profiles (Spec 05 design, "Contract capabilities and supported profiles").

A profile is a code constant. Logic asks a profile for a capability and never reads a contract's
status, so approving a contract changes the profile definition and no consumer branch.
"""

from dataclasses import dataclass
from enum import StrEnum


class Capability(StrEnum):
    PLAN_ACCESS = "plan_access"
    ROSTER_EXTENSION = "roster_extension"
    PROGRESS_COMPLETENESS = "progress_completeness"
    SESSION_FINISHED = "session_finished"
    MEASUREMENT_INDICATOR = "measurement_indicator"
    LINKAGE_GUARANTEES = "linkage_guarantees"
    PAIRING_GUARANTEE = "pairing_guarantee"
    SHARED_SNAPSHOT = "shared_snapshot"
    CANCELLATION = "cancellation"


@dataclass(frozen=True)
class ContractProfile:
    name: str
    capabilities: frozenset[Capability]

    def __post_init__(self) -> None:
        # XD-9: a missing-response statement is only valid when messages are linked reliably.
        if (
            Capability.PAIRING_GUARANTEE in self.capabilities
            and Capability.LINKAGE_GUARANTEES not in self.capabilities
        ):
            raise ValueError("pairing_guarantee requires linkage_guarantees")

    def has(self, capability: Capability) -> bool:
        return capability in self.capabilities


CURRENT = ContractProfile("current", frozenset())

DRAFTED = ContractProfile(
    "drafted",
    frozenset(
        {
            Capability.PLAN_ACCESS,
            Capability.ROSTER_EXTENSION,
            Capability.PROGRESS_COMPLETENESS,
            Capability.SESSION_FINISHED,
            Capability.MEASUREMENT_INDICATOR,
            Capability.SHARED_SNAPSHOT,
        }
    ),
)

FULL_HISTORY = ContractProfile(
    "full_history",
    DRAFTED.capabilities | {Capability.LINKAGE_GUARANTEES, Capability.PAIRING_GUARANTEE},
)

PROFILES: dict[str, ContractProfile] = {p.name: p for p in (CURRENT, DRAFTED, FULL_HISTORY)}
