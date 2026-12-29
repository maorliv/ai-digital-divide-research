"""Researcher HTTP routes of the monitoring module (sync endpoints, read-only).
Every response is `Cache-Control: no-store`. No participant code, output or message is placed in
a URL or a log line.
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, Response
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import Clock, get_clock
from app.core.config import Settings, get_settings
from app.core.database import make_engine
from app.core.ids import EntityId
from app.core.routing import researcher_router
from app.modules.monitoring import assembly
from app.modules.monitoring.assumptions import DRAFTED, ContractProfile
from app.modules.monitoring.errors import ExperimentNotFoundForMonitoring
from app.modules.monitoring.gateways import Providers
from app.modules.monitoring.providers import real_providers
from app.modules.monitoring.schemas import OverviewOut
from app.modules.monitoring.snapshot import read_snapshot


@lru_cache
def _default_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=make_engine(), expire_on_commit=False)


def get_snapshot_session_factory() -> sessionmaker[Session]:
    return _default_session_factory()


def get_providers() -> Providers:
    return real_providers()


def get_profile() -> ContractProfile:
    # The contracts are Agreed, so the drafted capabilities are the supported profile.
    return DRAFTED


SessionFactoryDep = Annotated[sessionmaker[Session], Depends(get_snapshot_session_factory)]
ProvidersDep = Annotated[Providers, Depends(get_providers)]
ProfileDep = Annotated[ContractProfile, Depends(get_profile)]
ClockDep = Annotated[Clock, Depends(get_clock)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@researcher_router.get(
    "/experiments/{experiment_id}/monitoring/overview", response_model=OverviewOut
)
def get_overview(
    experiment_id: EntityId,
    response: Response,
    sessions: SessionFactoryDep,
    providers: ProvidersDep,
    profile: ProfileDep,
    clock: ClockDep,
    settings: SettingsDep,
) -> OverviewOut:
    response.headers["Cache-Control"] = "no-store"
    try:
        with read_snapshot(sessions, clock) as snap:
            return assembly.build_overview(
                snap, providers, profile, experiment_id, settings.release_scope
            )
    except ExperimentNotFoundForMonitoring:
        raise HTTPException(
            status_code=404,
            detail={"code": "experiment_not_found"},
            headers={"Cache-Control": "no-store"},
        ) from None
