from datetime import UTC, datetime

from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.diagnostics.rules.metrics import (
    ErrorRateRule,
    LatencyRule,
)
from sentinel_ai.diagnostics.rules.networking import (
    ServiceSelectorRule,
)
from sentinel_ai.diagnostics.rules.resources import (
    ResourceQuotaRule,
)
from sentinel_ai.diagnostics.rules.workloads import (
    CrashLoopRule,
    ImagePullRule,
    OOMKilledRule,
)
from sentinel_ai.models.evidence import (
    ContainerEvidence,
    EventEvidence,
    IncidentEvidence,
    PodEvidence,
)
from sentinel_ai.models.metrics import (
    MetricEvidence,
    MetricSample,
    MetricSeries,
    MetricsEvidence,
)
from sentinel_ai.models.resources import (
    CollectionError,
    ResourceEvidence,
)


def make_incident(**kwargs):

    return IncidentEvidence(
        cluster_context="test",
        namespace="test",
        **kwargs,
    )


def make_pod(**kwargs):

    return PodEvidence(
        name="payment-pod",
        namespace="test",
        phase="Running",
        **kwargs,
    )


def make_container(**kwargs):

    values = {
        "name": "payment",
        "image": "payment:v1",
        "ready": False,
        "restart_count": 3,
        "state": "waiting",
    }

    values.update(kwargs)

    return ContainerEvidence(**values)


def make_metric(name, value):

    return MetricEvidence(
        name=name,
        query="synthetic-test",
        unit="test",
        series=[
            MetricSeries(
                samples=[
                    MetricSample(
                        timestamp=datetime.now(UTC),
                        value=value,
                    )
                ]
            )
        ],
    )


def test_image_pull_failure():

    pod = make_pod(containers=[make_container(reason="ImagePullBackOff")])

    context = DiagnosticContext(make_incident(pods=[pod]))

    findings = ImagePullRule().evaluate(context)

    assert len(findings) == 1
    assert findings[0].rule_id == "K8S001"
    assert pod.evidence_id in findings[0].evidence_ids


def test_oom_killed():

    pod = make_pod(
        containers=[
            make_container(
                last_termination_reason="OOMKilled",
                last_exit_code=137,
            )
        ]
    )

    context = DiagnosticContext(make_incident(pods=[pod]))

    findings = OOMKilledRule().evaluate(context)

    assert len(findings) == 1
    assert findings[0].rule_id == "K8S002"


def test_crash_loop():

    pod = make_pod(containers=[make_container(reason="CrashLoopBackOff")])

    context = DiagnosticContext(make_incident(pods=[pod]))

    findings = CrashLoopRule().evaluate(context)

    assert len(findings) == 1
    assert findings[0].rule_id == "K8S003"


def test_quota_failure():

    rs = ResourceEvidence(
        uid="rs-1",
        kind="ReplicaSet",
        name="payment-rs",
        namespace="test",
    )

    event = EventEvidence(
        resource="payment-rs",
        resource_uid="rs-1",
        reason="FailedCreate",
        message=("exceeded quota: workload-quota"),
    )

    quota = ResourceEvidence(
        kind="ResourceQuota",
        name="workload-quota",
        namespace="test",
    )

    context = DiagnosticContext(
        make_incident(
            resources=[rs, quota],
            events=[event],
        )
    )

    findings = ResourceQuotaRule().evaluate(context)

    assert len(findings) == 1

    assert findings[0].rule_id == "K8S004"

    assert quota.evidence_id in (findings[0].evidence_ids)


def test_service_selector_mismatch():

    pod = make_pod(labels={"app": "payment"})

    service = ResourceEvidence(
        kind="Service",
        name="payment",
        namespace="test",
        attributes={"selector": {"app": "payments"}},
    )

    context = DiagnosticContext(
        make_incident(
            pods=[pod],
            resources=[service],
        )
    )

    findings = ServiceSelectorRule().evaluate(context)

    assert len(findings) == 1
    assert findings[0].rule_id == "K8S005"


def test_service_matching_pods():

    pod = make_pod(labels={"app": "payment"})

    service = ResourceEvidence(
        kind="Service",
        name="payment",
        namespace="test",
        attributes={"selector": {"app": "payment"}},
    )

    context = DiagnosticContext(
        make_incident(
            pods=[pod],
            resources=[service],
        )
    )

    assert not ServiceSelectorRule().evaluate(context)


def test_missing_pod_permissions():

    service = ResourceEvidence(
        kind="Service",
        name="payment",
        namespace="test",
        attributes={"selector": {"app": "payment"}},
    )

    context = DiagnosticContext(
        make_incident(
            resources=[service],
            partial=True,
            errors=[
                CollectionError(
                    source="pods",
                    message="Forbidden",
                    status_code=403,
                )
            ],
        )
    )

    assert not ServiceSelectorRule().evaluate(context)


def test_elevated_error_rate():

    metrics = MetricsEvidence(
        namespace="test",
        source="prometheus",
        metrics=[
            make_metric("error_percentage", 25),
            make_metric("request_rate", 10),
        ],
    )

    context = DiagnosticContext(
        make_incident(),
        metrics,
    )

    findings = ErrorRateRule().evaluate(context)

    assert len(findings) == 1
    assert findings[0].rule_id == "MET001"


def test_elevated_latency():

    metrics = MetricsEvidence(
        namespace="test",
        source="prometheus",
        metrics=[
            make_metric("p95_latency", 0.96),
            make_metric("request_rate", 10),
        ],
    )

    context = DiagnosticContext(
        make_incident(),
        metrics,
    )

    findings = LatencyRule().evaluate(context)

    assert len(findings) == 1
    assert findings[0].rule_id == "MET002"


def test_zero_traffic():

    metrics = MetricsEvidence(
        namespace="test",
        source="prometheus",
        metrics=[
            make_metric("error_percentage", 25),
            make_metric("p95_latency", 1.0),
            make_metric("request_rate", 0),
        ],
    )

    context = DiagnosticContext(
        make_incident(),
        metrics,
    )

    assert not ErrorRateRule().evaluate(context)
    assert not LatencyRule().evaluate(context)
