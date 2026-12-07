import json
from pathlib import Path

from sentinel_ai.grounding.service import (
    GroundedDiagnosisService,
)
from sentinel_ai.llm.errors import (
    ProviderUnavailableError,
)
from sentinel_ai.models.grounded import (
    InvestigationContext,
)
from sentinel_ai.models.llm import (
    GatewayResult,
    LLMResponse,
)

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "evaluations"
    / "grounding"
    / "quota-incident.json"
)


def load_context():

    return InvestigationContext.model_validate_json(FIXTURE.read_bytes())


class FakeGateway:
    def __init__(
        self,
        content="{}",
        error=None,
    ):
        self.content = content
        self.error = error
        self.calls = 0

    def generate(self, request):

        self.calls += 1

        if self.error:
            raise self.error

        return GatewayResult(
            request_id=request.request_id,
            response=LLMResponse(
                provider="mock",
                model="test-model",
                content=self.content,
            ),
        )


def test_valid_ai_response():

    payload = {
        "summary": "Further investigation required.",
        "status": "insufficient_evidence",
        "hypotheses": [],
        "next_steps": [],
        "limitations": ["Causal evidence is insufficient."],
    }

    gateway = FakeGateway(content=json.dumps(payload))

    result = GroundedDiagnosisService(gateway).diagnose(load_context())

    assert result.mode == "ai_validated"
    assert gateway.calls == 1
    assert result.diagnosis is not None


def test_invalid_ai_response_fallback():

    context = load_context()

    gateway = FakeGateway(content="invalid JSON")

    result = GroundedDiagnosisService(gateway).diagnose(context)

    assert result.mode == "deterministic_only"

    assert result.failure_code == ("invalid_diagnosis")

    assert result.deterministic_findings == context.findings


def test_provider_failure_fallback():

    gateway = FakeGateway(error=ProviderUnavailableError("Unavailable"))

    result = GroundedDiagnosisService(gateway).diagnose(load_context())

    assert result.mode == "deterministic_only"
    assert result.failure_code == "unavailable"


def test_restricted_data_never_sent():

    context = load_context()

    context.data_classification = "restricted"

    gateway = FakeGateway()

    result = GroundedDiagnosisService(gateway).diagnose(context)

    assert gateway.calls == 0

    assert result.failure_code == ("data_egress_denied")


def test_empty_evidence_never_sent():

    context = load_context()

    context.evidence = []
    context.findings = []

    gateway = FakeGateway()

    result = GroundedDiagnosisService(gateway).diagnose(context)

    assert gateway.calls == 0

    assert result.failure_code == ("insufficient_evidence")
