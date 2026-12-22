"""Runtime participant flow and the public cross-module functions."""

from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.modules.runtime.gateways import ExperimentsGateway, ParticipantsGateway


class RuntimeService:
    """The participant flow over injected collaborators (design, Injected collaborators).

    Tests and the period before the providers exist pass contract-conforming fakes as the
    gateways. The real `participants` and `experiments` functions are wired in at the
    Minimum V1 integration checkpoint.
    """

    def __init__(
        self,
        db: Session,
        clock: Clock,
        participants: ParticipantsGateway,
        experiments: ExperimentsGateway,
    ) -> None:
        self.db = db
        self.clock = clock
        self.participants = participants
        self.experiments = experiments
