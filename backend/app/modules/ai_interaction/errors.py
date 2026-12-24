"""Domain exceptions of the ai_interaction module (design: Domain exceptions)."""

INVALID_CREDENTIAL = "invalid_credential"
CHAT_UNAVAILABLE = "chat_unavailable"


class Refusal(Exception):
    """The request is not allowed. Becomes 401 or 403."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class TechnicalFailure(Exception):
    """A failure outside the contract. The request fails closed. Becomes 503."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class RequestKeyReuse(Exception):
    """A committed request key was reused with different content. Becomes 409."""


class InteractionStoreError(Exception):
    """Reading interaction records failed technically. Never an empty list."""
