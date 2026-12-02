from sentinel_ai.models.evidence import IncidentEvidence
from sentinel_ai.models.resources import LogEvidence


def test_incident_evidence_defaults():
    evidence = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    assert evidence.pods == []
    assert evidence.events == []
    assert evidence.resources == []
    assert evidence.logs == []
    assert evidence.errors == []
    assert evidence.partial is False


def test_log_evidence_append():
    evidence = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    evidence.logs.append(
        LogEvidence(
            namespace="test",
            pod="payment-worker",
            container="worker",
            content="Application startup failed",
        )
    )

    assert len(evidence.logs) == 1
    assert evidence.logs[0].container == "worker"


def test_evidence_instances_are_isolated():
    first = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    second = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    first.logs.append(
        LogEvidence(
            namespace="test",
            pod="worker",
            container="worker",
            content="Test log",
        )
    )

    assert len(first.logs) == 1
    assert second.logs == []


def test_evidence_serialization_roundtrip():
    evidence = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    restored = IncidentEvidence.model_validate_json(evidence.model_dump_json())

    assert restored == evidence
