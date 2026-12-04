from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.diagnostics.rules.base import (
    DiagnosticRule,
)
from sentinel_ai.models.diagnosis import (
    Finding,
    FindingType,
    Recommendation,
    Severity,
)


class ImagePullRule(DiagnosticRule):
    rule_id = "K8S001"

    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        findings = []

        for pod in context.incident.pods:
            for container in pod.containers:
                if container.reason not in {
                    "ImagePullBackOff",
                    "ErrImagePull",
                }:
                    continue

                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        title="Container image pull failure",
                        resource=(f"{pod.name}/{container.name}"),
                        description=(f"Container cannot pull image {container.image}"),
                        severity=Severity.HIGH,
                        finding_type=FindingType.SYMPTOM,
                        confidence=0.98,
                        evidence_ids=[pod.evidence_id],
                        alternative_explanations=[
                            "Image or tag does not exist",
                            "Registry authentication failed",
                            "Registry connectivity failed",
                            "Registry rate limit exceeded",
                        ],
                        recommendations=[
                            Recommendation(
                                action=("Inspect image reference and registry access"),
                                rationale=(
                                    "Image pull failures have multiple possible causes"
                                ),
                                verification_steps=[
                                    "Inspect pod events",
                                    "Verify image and tag",
                                    "Verify imagePullSecrets",
                                    "Confirm registry access",
                                ],
                            )
                        ],
                    )
                )

        return findings


class OOMKilledRule(DiagnosticRule):
    rule_id = "K8S002"

    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        findings = []

        for pod in context.incident.pods:
            for container in pod.containers:
                if (
                    container.last_termination_reason != "OOMKilled"
                    and container.reason != "OOMKilled"
                ):
                    continue

                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        title="Container OOM termination",
                        resource=(f"{pod.name}/{container.name}"),
                        description=("Kubernetes reports an OOMKilled container state"),
                        severity=Severity.HIGH,
                        finding_type=FindingType.SYMPTOM,
                        confidence=0.99,
                        evidence_ids=[pod.evidence_id],
                        alternative_explanations=[
                            "Container memory limit exceeded",
                            "Application memory leak",
                            "Unexpected memory demand",
                            "Node-level memory pressure",
                        ],
                        recommendations=[
                            Recommendation(
                                action=("Investigate memory usage and limits"),
                                rationale=(
                                    "Increasing memory limits "
                                    "without profiling may "
                                    "hide the underlying issue"
                                ),
                                verification_steps=[
                                    "Inspect memory limits",
                                    "Review memory usage history",
                                    "Check node memory pressure",
                                    "Profile application memory",
                                ],
                            )
                        ],
                    )
                )

        return findings


class CrashLoopRule(DiagnosticRule):
    rule_id = "K8S003"

    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        findings = []

        for pod in context.incident.pods:
            for container in pod.containers:
                if container.reason != "CrashLoopBackOff":
                    continue

                matching_logs = [
                    log
                    for log in context.incident.logs
                    if log.pod == pod.name
                    and log.namespace == pod.namespace
                    and log.container == container.name
                ]

                evidence_ids = [
                    pod.evidence_id,
                    *[log.evidence_id for log in matching_logs],
                ]

                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        title="Repeated container crashes",
                        resource=(f"{pod.name}/{container.name}"),
                        description=(
                            "Container is in restart backoff. "
                            f"Restart count: "
                            f"{container.restart_count}"
                        ),
                        severity=Severity.HIGH,
                        finding_type=FindingType.SYMPTOM,
                        confidence=0.98,
                        evidence_ids=evidence_ids,
                        alternative_explanations=[
                            "Invalid application configuration",
                            "Application startup exception",
                            "Dependency unavailable",
                            "Failing liveness probe",
                        ],
                        recommendations=[
                            Recommendation(
                                action=("Investigate previous container termination"),
                                rationale=(
                                    "CrashLoopBackOff is a symptom, not a root cause"
                                ),
                                verification_steps=[
                                    "Inspect previous logs",
                                    "Check termination reason",
                                    "Check application configuration",
                                    "Review probe configuration",
                                ],
                            )
                        ],
                    )
                )

        return findings
