from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class FindingType(StrEnum):
    ROOT_CAUSE = "root_cause"
    SYMPTOM = "symptom"
    CONTRIBUTING_FACTOR = "contributing_factor"


class Recommendation(BaseModel):
    action: str
    rationale: str

    verification_steps: list[str] = Field(default_factory=list)

    requires_approval: bool = True


class Finding(BaseModel):
    finding_id: str = Field(default_factory=lambda: str(uuid4()))

    rule_id: str
    title: str
    description: str
    resource: str

    severity: Severity
    finding_type: FindingType

    confidence: float = Field(
        ge=0.0,
        le=1.0,
    )

    evidence_ids: list[str] = Field(min_length=1)

    alternative_explanations: list[str] = Field(default_factory=list)

    recommendations: list[Recommendation] = Field(default_factory=list)


class DiagnosisReport(BaseModel):
    report_id: str = Field(default_factory=lambda: str(uuid4()))

    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    incident_id: str
    namespace: str

    findings: list[Finding] = Field(default_factory=list)

    warnings: list[str] = Field(default_factory=list)

    evaluated_rules: list[str] = Field(default_factory=list)

    partial: bool = False
