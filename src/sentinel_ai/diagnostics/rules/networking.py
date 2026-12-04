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


class ServiceSelectorRule(DiagnosticRule):
    rule_id = "K8S005"

    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        findings = []

        if any(error.source == "pods" for error in context.incident.errors):
            return findings

        pods = context.incident.pods

        for service in context.resources("Service"):
            attributes = service.attributes

            if attributes.get("type") == "ExternalName":
                continue

            selector = attributes.get(
                "selector",
                {},
            )

            if not selector:
                continue

            matching_pods = [
                pod
                for pod in pods
                if all(pod.labels.get(key) == value for key, value in selector.items())
            ]

            if matching_pods:
                continue

            endpoint_slices = [
                item
                for item in context.resources("EndpointSlice")
                if item.attributes.get("service_name") == service.name
            ]

            if any(item.attributes.get("endpoints") for item in endpoint_slices):
                continue

            evidence_ids = [
                service.evidence_id,
                *[item.evidence_id for item in endpoint_slices],
            ]

            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    title="Service has no matching pods",
                    resource=service.name,
                    description=(
                        f"No collected pod labels match the Service selector {selector}"
                    ),
                    severity=Severity.HIGH,
                    finding_type=FindingType.SYMPTOM,
                    confidence=0.95,
                    evidence_ids=evidence_ids,
                    alternative_explanations=[
                        "Incorrect Service selector",
                        "Workload scaled to zero",
                        "Workload not yet deployed",
                        "Pod creation failure",
                    ],
                    recommendations=[
                        Recommendation(
                            action=(
                                "Compare Service selectors "
                                "with intended workload labels"
                            ),
                            rationale=(
                                "No matching pods does not automatically prove a typo"
                            ),
                            verification_steps=[
                                "Inspect Service selector",
                                "Inspect workload pod labels",
                                "Inspect desired replicas",
                                "Verify EndpointSlices",
                            ],
                        )
                    ],
                )
            )

        return findings
