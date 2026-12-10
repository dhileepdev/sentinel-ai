from typing import Protocol

from sentinel_ai.models.memory import (
    InvestigationState,
)


class InvestigationRepository(Protocol):
    def create(
        self,
        state: InvestigationState,
    ) -> InvestigationState: ...

    def load(
        self,
        investigation_id: str,
    ) -> InvestigationState: ...

    def save(
        self,
        state: InvestigationState,
        *,
        expected_revision: int,
    ) -> InvestigationState: ...
