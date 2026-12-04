import pytest

from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.models.evidence import (
    IncidentEvidence,
    PodEvidence,
)
from sentinel_ai.models.metrics import (
    MetricsEvidence,
)
from sentinel_ai.models.resources import (
    OwnerReference,
    ResourceEvidence,
)


def test_owner_chain():

    deployment = ResourceEvidence(
        uid="deployment-1",
        kind="Deployment",
        name="payment",
        namespace="test",
    )

    rs = ResourceEvidence(
        uid="rs-1",
        kind="ReplicaSet",
        name="payment-rs",
        namespace="test",
        owners=[
            OwnerReference(
                uid="deployment-1",
                kind="Deployment",
                name="payment",
                controller=True,
            )
        ],
    )

    pod = PodEvidence(
        name="payment-pod",
        namespace="test",
        phase="Running",
        owners=[
            OwnerReference(
                uid="rs-1",
                kind="ReplicaSet",
                name="payment-rs",
                controller=True,
            )
        ],
    )

    incident = IncidentEvidence(
        cluster_context="test",
        namespace="test",
        pods=[pod],
        resources=[deployment, rs],
    )

    context = DiagnosticContext(incident)

    chain = context.owner_chain(pod)

    assert [item.kind for item in chain] == [
        "ReplicaSet",
        "Deployment",
    ]


def test_namespace_mismatch():

    incident = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    metrics = MetricsEvidence(
        namespace="another-namespace",
        source="prometheus",
    )

    with pytest.raises(ValueError):
        DiagnosticContext(
            incident,
            metrics,
        )


def test_unknown_evidence():

    incident = IncidentEvidence(
        cluster_context="test",
        namespace="test",
    )

    context = DiagnosticContext(incident)

    assert not context.valid_evidence(["nonexistent-id"])
