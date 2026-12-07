from typing import Protocol

from sentinel_ai.grounding.catalog import (
    EvidenceCatalog,
)
from sentinel_ai.grounding.errors import (
    DataEgressDeniedError,
    GroundingError,
)
from sentinel_ai.grounding.prompts import (
    build_diagnosis_request,
)
from sentinel_ai.grounding.validator import (
    GroundingValidator,
)
from sentinel_ai.llm.errors import LLMError
from sentinel_ai.models.grounded import (
    DiagnosisResult,
    InvestigationContext,
)
from sentinel_ai.models.llm import (
    GatewayResult,
    LLMRequest,
)


class DiagnosisGateway(Protocol):
    def generate(
        self,
        request: LLMRequest,
    ) -> GatewayResult: ...


class GroundedDiagnosisService:
    def __init__(
        self,
        gateway: DiagnosisGateway,
        validator: GroundingValidator | None = None,
    ):
        self.gateway = gateway

        self.validator = validator if validator is not None else GroundingValidator()

    @staticmethod
    def _fallback(
        context: InvestigationContext,
        failure_code: str,
    ) -> DiagnosisResult:

        return DiagnosisResult(
            investigation_id=(context.investigation_id),
            mode="deterministic_only",
            deterministic_findings=(context.findings),
            failure_code=failure_code,
        )

    def diagnose(
        self,
        context: InvestigationContext,
    ) -> DiagnosisResult:

        # Invalid input must fail before inference.
        catalog = EvidenceCatalog(context)

        try:
            if context.data_classification != "synthetic":
                raise DataEgressDeniedError("Restricted evidence is not authorized")

            if not catalog.evidence:
                return self._fallback(
                    context,
                    "insufficient_evidence",
                )

            request = build_diagnosis_request(context)

            result = self.gateway.generate(request)

            diagnosis = self.validator.validate(
                result.response.content,
                catalog,
            )

            return DiagnosisResult(
                investigation_id=(context.investigation_id),
                mode="ai_validated",
                deterministic_findings=(context.findings),
                diagnosis=diagnosis,
                provider=result.response.provider,
                model=result.response.model,
            )

        except (
            GroundingError,
            LLMError,
        ) as exc:
            return self._fallback(
                context,
                exc.code,
            )
