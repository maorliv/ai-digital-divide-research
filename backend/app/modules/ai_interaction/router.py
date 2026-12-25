"""Participant HTTP routes of the ai_interaction module (design, Participant HTTP API).

`main.py` includes this router only in Full V1 (design C2, JD-4).
"""

from http import HTTPStatus

from fastapi import APIRouter, HTTPException

from app.core.ids import EntityId
from app.core.routing import API_PREFIX

router = APIRouter(prefix=f"{API_PREFIX}/ai-interaction", tags=["ai-interaction"])

MESSAGES = "/activities/{activity_id}/messages"


# The chat turn (Batch 3) and the history (Batch 4) are not implemented yet, so both
# routes fail closed and serve nothing.
@router.post(MESSAGES)
def send_message(activity_id: EntityId) -> None:
    raise HTTPException(status_code=HTTPStatus.NOT_IMPLEMENTED)


@router.get(MESSAGES)
def get_history(activity_id: EntityId) -> None:
    raise HTTPException(status_code=HTTPStatus.NOT_IMPLEMENTED)
