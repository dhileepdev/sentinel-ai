from sentinel_ai.grounding.errors import (
    InvalidCatalogError,
)
from sentinel_ai.models.grounded import (
    DeterministicFinding,
    EvidenceRecord,
    InvestigationContext,
)


class EvidenceCatalog:
    def __init__(
        self,
        context: InvestigationContext,
    ):
        self.context = context

        self.evidence: dict[str, EvidenceRecord] = {}

        self.findings: dict[str, DeterministicFinding] = {}

        for record in context.evidence:
            if record.evidence_id in self.evidence:
                raise InvalidCatalogError("Duplicate evidence identifier")

            self.evidence[record.evidence_id] = record

        for finding in context.findings:
            if finding.finding_id in self.findings:
                raise InvalidCatalogError("Duplicate finding identifier")

            references = set(finding.evidence_ids)

            if not references.issubset(self.evidence):
                raise InvalidCatalogError("Finding references missing evidence")

            self.findings[finding.finding_id] = finding

    def has_evidence(
        self,
        evidence_id: str,
    ) -> bool:
        return evidence_id in self.evidence

    def has_finding(
        self,
        finding_id: str,
    ) -> bool:
        return finding_id in self.findings

    def finding_evidence(
        self,
        finding_id: str,
    ) -> set[str]:
        return set(self.findings[finding_id].evidence_ids)
