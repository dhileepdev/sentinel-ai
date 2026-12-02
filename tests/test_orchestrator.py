from unittest.mock import Mock

from kubernetes import client
from kubernetes.client.exceptions import ApiException

from sentinel_ai.collectors.orchestrator import (
    EvidenceOrchestrator,
)
from sentinel_ai.models.evidence import IncidentEvidence


def test_partial_collection():

    orchestrator = EvidenceOrchestrator(
        context="test",
        api_client=Mock(spec=client.ApiClient),
    )

    evidence = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    operation = Mock(side_effect=ApiException(status=403))

    result = orchestrator._safe_collect(
        evidence,
        "services",
        operation,
        [],
    )

    assert result == []
    assert evidence.partial is True
    assert len(evidence.errors) == 1
    assert evidence.errors[0].source == "services"
    assert evidence.errors[0].status_code == 403


def test_successful_collection():

    orchestrator = EvidenceOrchestrator(
        context="test",
        api_client=Mock(spec=client.ApiClient),
    )

    evidence = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    result = orchestrator._safe_collect(
        evidence,
        "pods",
        lambda: ["pod-1"],
        [],
    )

    assert result == ["pod-1"]
    assert evidence.partial is False
    assert evidence.errors == []
