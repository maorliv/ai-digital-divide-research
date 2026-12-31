"""Binds the gateways to the real provider service functions and their named read errors.
Only a provider's public `service`, `schemas` and `errors` modules are imported (UT-10).
"""

from typing import Any

from app.modules.ai_interaction.errors import InteractionStoreError
from app.modules.ai_interaction.service import list_interactions
from app.modules.experiments.errors import (
    DefinitionRefNotFound,
    ExperimentBusy,
    ExperimentNotFound,
    PathNotFound,
    StoredDefinitionInvalid,
)
from app.modules.experiments.service import get_definition_labels, get_execution_path
from app.modules.monitoring.gateways import ProviderOp, Providers
from app.modules.participants.errors import ParticipantNotFound
from app.modules.participants.service import list_participants
from app.modules.runtime.service import get_progress, list_submissions


def _labels(db: Any, request: dict[str, Any], definition_ref: Any) -> Any:
    return get_definition_labels(db, definition_ref=definition_ref, **request)


def real_providers() -> Providers:
    return Providers(
        list_participants=ProviderOp(
            "roster",
            list_participants,
            not_found=(ExperimentNotFound,),
            technical=(ExperimentBusy,),
        ),
        get_definition_labels=ProviderOp("labels", _labels, not_found=(DefinitionRefNotFound,)),
        get_execution_path=ProviderOp(
            "plan",
            get_execution_path,
            not_found=(PathNotFound, DefinitionRefNotFound),
            technical=(StoredDefinitionInvalid,),
        ),
        list_submissions=ProviderOp("submissions", list_submissions),
        get_progress=ProviderOp("progress", get_progress, not_found=(ParticipantNotFound,)),
        # Only the history load (L3) calls this, and its route exists only in Full V1.
        list_interactions=ProviderOp(
            "interactions", list_interactions, technical=(InteractionStoreError,)
        ),
    )
