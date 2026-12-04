from abc import ABC, abstractmethod

from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.models.diagnosis import Finding


class DiagnosticRule(ABC):
    rule_id: str

    @abstractmethod
    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        raise NotImplementedError
