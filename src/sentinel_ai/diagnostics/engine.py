from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.diagnostics.rules.base import (
    DiagnosticRule,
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
from sentinel_ai.models.diagnosis import (
    DiagnosisReport,
    Finding,
    FindingType,
    Severity,
)

SEVERITY_RANK = {
    Severity.CRITICAL: 5,
    Severity.HIGH: 4,
    Severity.MEDIUM: 3,
    Severity.LOW: 2,
    Severity.INFO: 1,
}

TYPE_RANK = {
    FindingType.ROOT_CAUSE: 3,
    FindingType.CONTRIBUTING_FACTOR: 2,
    FindingType.SYMPTOM: 1,
}


def default_rules() -> list[DiagnosticRule]:

    return [
        ImagePullRule(),
        OOMKilledRule(),
        CrashLoopRule(),
        ResourceQuotaRule(),
        ServiceSelectorRule(),
        ErrorRateRule(),
        LatencyRule(),
    ]


class DiagnosticEngine:
    def __init__(
        self,
        rules: list[DiagnosticRule] | None = None,
    ):
        self.rules = rules if rules is not None else default_rules()

        rule_ids = [rule.rule_id for rule in self.rules]

        if len(rule_ids) != len(set(rule_ids)):
            raise ValueError("Duplicate diagnostic rule IDs")

    @staticmethod
    def _rank(
        finding: Finding,
    ) -> tuple[int, int, float]:

        return (
            SEVERITY_RANK[finding.severity],
            TYPE_RANK[finding.finding_type],
            finding.confidence,
        )

    def diagnose(
        self,
        context: DiagnosticContext,
    ) -> DiagnosisReport:

        report = DiagnosisReport(
            incident_id=context.incident.incident_id,
            namespace=context.incident.namespace,
            partial=context.incident.partial,
        )

        if context.metrics is None:
            report.warnings.append("Prometheus evidence not provided")

        elif context.metrics.partial:
            report.partial = True

            report.warnings.append("Prometheus collection was incomplete")

        if context.incident.partial:
            report.warnings.append("Kubernetes collection was incomplete")

        findings_by_key: dict[tuple[str, str], Finding] = {}

        for rule in self.rules:
            report.evaluated_rules.append(rule.rule_id)

            for finding in rule.evaluate(context):
                if not context.valid_evidence(finding.evidence_ids):
                    report.partial = True

                    report.warnings.append(
                        f"{rule.rule_id} returned invalid evidence references"
                    )

                    continue

                key = (
                    finding.rule_id,
                    finding.resource,
                )

                existing = findings_by_key.get(key)

                if existing is None:
                    findings_by_key[key] = finding

                    continue

                combined_ids = list(
                    dict.fromkeys(existing.evidence_ids + finding.evidence_ids)
                )

                selected = (
                    finding if self._rank(finding) > self._rank(existing) else existing
                )

                findings_by_key[key] = selected.model_copy(
                    update={"evidence_ids": combined_ids}
                )

        report.findings = sorted(
            findings_by_key.values(),
            key=self._rank,
            reverse=True,
        )

        if not report.findings:
            report.warnings.append(
                "No diagnostic rules matched. This does not establish system health."
            )

        return report
