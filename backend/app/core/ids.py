import uuid
from typing import Annotated

from pydantic import Field

# Single place to change the identifier type (Spec 01 U-16).
EntityId = uuid.UUID
EntityIdField = Annotated[EntityId, Field(description="UUID identifier")]


def new_id() -> EntityId:
    return uuid.uuid4()
