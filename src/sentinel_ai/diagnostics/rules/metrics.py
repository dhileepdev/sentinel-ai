from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.diagnostics.rules.base import (
    DiagnosticRule,
)
from sentinel_ai.diagnostics.slo import (
    assess_availability,
)
from sentinel_ai.models.diagnosis import (
    Finding,
    FindingType,
    Recommendation,
    Severity,
)


class ErrorRateRule(DiagnosticRule):
    rule_id = "MET001"

    def __init__(
        self,
        target_availability: float = 99.9,
    ):
        self.target_availability = target_availability

    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        value = context.metric_value("error_percentage")

        request_rate = context.metric_value("request_rate")

        if value is None or request_rate is None or request_rate <= 0:
            return []

        assessment = assess_availability(
            error_percentage=value,
            target_availability=self.target_availability,
        )

        if not assessment.breached:
            return []

        metric = context.metrics_by_name["error_percentage"]

        request_metric = context.metrics_by_name["request_rate"]

        severity = Severity.HIGH if assessment.burn_rate >= 14.4 else Severity.MEDIUM

        return [
            Finding(
                rule_id=self.rule_id,
                title="Elevated HTTP error rate",
                resource=context.incident.namespace,
                description=(
                    f"Observed HTTP error rate: {value:.2f}%. "
                    f"Short-window error-budget burn rate: "
                    f"{assessment.burn_rate:.2f}x."
                ),
                severity=severity,
                finding_type=FindingType.SYMPTOM,
                confidence=0.99,
                evidence_ids=[
                    metric.evidence_id,
                    request_metric.evidence_id,
                ],
                alternative_explanations=[
                    "Application exception",
                    "Downstream dependency failure",
                    "Recent deployment regression",
                    "Resource saturation",
                ],
                recommendations=[
                    Recommendation(
                        action=("Investigate HTTP 5xx responses"),
                        rationale=(
                            "Elevated errors indicate application-level degradation"
                        ),
                        verification_steps=[
                            "Inspect application logs",
                            "Review recent deployments",
                            "Check downstream dependencies",
                            "Compare longer SLO windows",
                        ],
                    )
                ],
            )
        ]


class LatencyRule(DiagnosticRule):
    rule_id = "MET002"

    def __init__(
        self,
        threshold_seconds: float = 0.5,
    ):
        self.threshold_seconds = threshold_seconds

    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        value = context.metric_value("p95_latency")

        request_rate = context.metric_value("request_rate")

        if (
            value is None
            or request_rate is None
            or request_rate <= 0
            or value <= self.threshold_seconds
        ):
            return []

        metric = context.metrics_by_name["p95_latency"]

        request_metric = context.metrics_by_name["request_rate"]

        return [
            Finding(
                rule_id=self.rule_id,
                title="Elevated P95 latency",
                resource=context.incident.namespace,
                description=(
                    f"P95 latency is {value * 1000:.0f}ms; "
                    f"threshold is "
                    f"{self.threshold_seconds * 1000:.0f}ms"
                ),
                severity=Severity.HIGH,
                finding_type=FindingType.SYMPTOM,
                confidence=0.98,
                evidence_ids=[
                    metric.evidence_id,
                    request_metric.evidence_id,
                ],
                alternative_explanations=[
                    "Database query latency",
                    "Connection pool exhaustion",
                    "CPU throttling",
                    "Network congestion",
                    "Downstream service latency",
                ],
                recommendations=[
                    Recommendation(
                        action=(
                            "Investigate request latency "
                            "across application dependencies"
                        ),
                        rationale=(
                            "Latency metrics identify degradation but not its origin"
                        ),
                        verification_steps=[
                            "Inspect distributed traces",
                            "Check CPU throttling",
                            "Review database latency",
                            "Check connection pool metrics",
                        ],
                    )
                ],
            )
        ]
