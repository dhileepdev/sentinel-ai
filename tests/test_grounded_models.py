import pytest
from pydantic import ValidationError

from sentinel_ai.models.grounded import (
    EvidenceRecord,
    InvestigationContext,
)


def test_evidence_record():

    record = EvidenceRecord(
        evidence_id="E001",
        source="kubernetes",
        resource="pod/test",
        observation="Pod is pending",
    )

    assert record.evidence_id == "E001"


def test_unknown_field_rejected():

    with pytest.raises(ValidationError):
        EvidenceRecord(
            evidence_id="E001",
            source="kubernetes",
            resource="pod/test",
            observation="Pod is pending",
            execute_command="unexpected",
        )


def test_invalid_evidence_id():

    with pytest.raises(ValidationError):
        EvidenceRecord(
            evidence_id="invalid",
            source="kubernetes",
            resource="pod/test",
            observation="Pod is pending",
        )


def test_default_classification_restricted():

    context = InvestigationContext(
        investigation_id="test",
        namespace="default",
        evidence=[],
    )

    assert context.data_classification == "restricted"


def test_existing_incident_evidence_contract():

    from sentinel_ai.models.evidence import (
        IncidentEvidence,
    )

    fields = IncidentEvidence.model_fields

    assert "logs" in fields
    assert "resources" in fields
    assert "errors" in fields
