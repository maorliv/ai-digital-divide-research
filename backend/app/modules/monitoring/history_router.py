"""Researcher route of the Full V1 conversation history (L3, read-only).

Composed into the application only when `release_scope` is `full` (`main.py`), so in Minimum V1
the route does not exist and no interaction record can be requested through it (7.4, 16.1).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.ids import EntityId
from app.core.routing import API_PREFIX
from app.modules.monitoring import history
from app.modules.monitoring.assumptions import FULL_HISTORY, ContractProfile
from app.modules.monitoring.errors import (
    ExperimentNotFoundForMonitoring,
    ParticipantNotInExperiment,
)
from app.modules.monitoring.router import (
    ClockDep,
    GenerationQuery,
    ProvidersDep,
    SessionFactoryDep,
    SettingsDep,
    _not_found,
)
from app.modules.monitoring.schemas import HistoryOut
from app.modules.monitoring.snapshot import read_snapshot

history_router = APIRouter(prefix=f"{API_PREFIX}/researcher", tags=["researcher"])


def get_history_profile() -> ContractProfile:
    # The records contract states the linkage and pairing guarantees as agreed.
    return FULL_HISTORY


HistoryProfileDep = Annotated[ContractProfile, Depends(get_history_profile)]


@history_router.get(
    "/experiments/{experiment_id}/monitoring/participants/{participant_id}/history",
    response_model=HistoryOut,
)
def get_participant_history(
    experiment_id: EntityId,
    participant_id: EntityId,
    response: Response,
    sessions: SessionFactoryDep,
    providers: ProvidersDep,
    profile: HistoryProfileDep,
    clock: ClockDep,
    settings: SettingsDep,
    request_generation: GenerationQuery = None,
) -> HistoryOut:
    response.headers["Cache-Control"] = "no-store"
    try:
        with read_snapshot(sessions, clock) as snap:
            return history.build_history(
                snap,
                providers,
                profile,
                experiment_id,
                participant_id,
                settings.release_scope,
                request_generation,
            )
    except ExperimentNotFoundForMonitoring:
        raise _not_found("experiment_not_found") from None
    except ParticipantNotInExperiment:
        raise _not_found("participant_not_in_experiment") from None
