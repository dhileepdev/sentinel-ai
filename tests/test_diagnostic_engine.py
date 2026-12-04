import pytest

from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.diagnostics.engine import (
    DiagnosticEngine,
)
from sentinel_ai.diagnostics.rules.base import (
    DiagnosticRule,
)
from sentinel_ai.diagnostics.rules.workloads import (
    ImagePullRule,
)
from sentinel_ai.models.diagnosis import (
    Finding,
    FindingType,
    Severity,
)
from sentinel_ai.models.evidence import (
    IncidentEvidence,
)


class InvalidEvidenceRule(DiagnosticRule):
    rule_id = "TEST001"

    def evaluate(self, context):

        return [
            Finding(
                rule_id=self.rule_id,
                title="Invalid finding",
                description="Synthetic invalid evidence",
                resource="test",
                severity=Severity.HIGH,
                finding_type=FindingType.ROOT_CAUSE,
                confidence=0.99,
                evidence_ids=["nonexistent-evidence"],
            )
        ]


def make_context():

    return DiagnosticContext(
        IncidentEvidence(
            cluster_context="test",
            namespace="test",
        )
    )


def test_invalid_evidence_rejected():

    engine = DiagnosticEngine(rules=[InvalidEvidenceRule()])

    report = engine.diagnose(make_context())

    assert report.findings == []
    assert report.partial is True

    assert any("invalid evidence references" in warning for warning in report.warnings)


def test_duplicate_rule_ids():

    with pytest.raises(ValueError):
        DiagnosticEngine(
            rules=[
                ImagePullRule(),
                ImagePullRule(),
            ]
        )


def test_empty_findings_not_healthy():

    engine = DiagnosticEngine(rules=[])

    report = engine.diagnose(make_context())

    assert report.findings == []

    assert any(
        "does not establish system health" in warning for warning in report.warnings
    )
