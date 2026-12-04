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


class ResourceQuotaRule(DiagnosticRule):
    rule_id = "K8S004"

    def evaluate(
        self,
        context: DiagnosticContext,
    ) -> list[Finding]:

        findings = []

        quotas = context.resources("ResourceQuota")

        for rs in context.resources("ReplicaSet"):
            if not rs.uid:
                continue

            events = context.events_for(rs.uid)

            for event in events:
                if event.reason != "FailedCreate":
                    continue

                message = (event.message or "").lower()

                if "exceeded quota" not in message:
                    continue

                evidence_ids = [
                    rs.evidence_id,
                    event.evidence_id,
                ]

                matched_quotas = [
                    quota
                    for quota in quotas
                    if f"exceeded quota: {quota.name}".lower() in message
                ]

                evidence_ids.extend(quota.evidence_id for quota in matched_quotas)

                for owner in rs.owners:
                    if owner.kind != "Deployment":
                        continue

                    deployment = context.resources_by_uid.get(owner.uid)

                    if deployment:
                        evidence_ids.append(deployment.evidence_id)

                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        title="ResourceQuota admission rejection",
                        resource=rs.name,
                        description=(
                            "ReplicaSet pod creation was "
                            "rejected because namespace "
                            "resource quota was exceeded"
                        ),
                        severity=Severity.HIGH,
                        finding_type=FindingType.ROOT_CAUSE,
                        confidence=0.99,
                        evidence_ids=list(dict.fromkeys(evidence_ids)),
                        recommendations=[
                            Recommendation(
                                action=(
                                    "Review quota allocation and workload requests"
                                ),
                                rationale=(
                                    "Increasing replicas alone "
                                    "will not bypass admission "
                                    "quota restrictions"
                                ),
                                verification_steps=[
                                    "Inspect ResourceQuota usage",
                                    "Review pod resource requests",
                                    "Review desired replica count",
                                    "Review rollout surge capacity",
                                    "Confirm successful pod creation",
                                ],
                            )
                        ],
                    )
                )

        return findings
