from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )


class EvidenceRecord(StrictModel):
    evidence_id: str = Field(pattern=r"^E[0-9]{3,6}$")

    source: Literal[
        "kubernetes",
        "prometheus",
        "deterministic",
    ]

    resource: str = Field(
        min_length=1,
        max_length=200,
    )

    observation: str = Field(
        min_length=1,
        max_length=2000,
    )


class DeterministicFinding(StrictModel):
    finding_id: str = Field(pattern=r"^F[0-9]{3,6}$")

    rule_id: str = Field(
        min_length=1,
        max_length=100,
    )

    summary: str = Field(
        min_length=1,
        max_length=1000,
    )

    evidence_ids: list[str] = Field(
        min_length=1,
        max_length=20,
    )


class InvestigationContext(StrictModel):
    investigation_id: str = Field(
        min_length=1,
        max_length=100,
    )

    namespace: str = Field(
        min_length=1,
        max_length=63,
    )

    evidence: list[EvidenceRecord] = Field(
        max_length=100,
    )

    findings: list[DeterministicFinding] = Field(
        default_factory=list,
        max_length=30,
    )

    partial: bool = False

    data_classification: Literal[
        "synthetic",
        "restricted",
    ] = "restricted"


class Hypothesis(StrictModel):
    title: str = Field(
        min_length=1,
        max_length=200,
    )

    explanation: str = Field(
        min_length=1,
        max_length=1500,
    )

    confidence: Literal[
        "low",
        "medium",
        "high",
    ]

    evidence_ids: list[str] = Field(
        min_length=1,
        max_length=20,
    )

    finding_ids: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    uncertainties: list[str] = Field(
        min_length=1,
        max_length=10,
    )


class InvestigationStep(StrictModel):
    description: str = Field(
        min_length=1,
        max_length=500,
    )

    evidence_ids: list[str] = Field(
        min_length=1,
        max_length=20,
    )

    category: Literal[
        "inspect_events",
        "inspect_workloads",
        "inspect_metrics",
        "inspect_logs",
        "inspect_configuration",
    ]


class GroundedDiagnosis(StrictModel):
    summary: str = Field(
        min_length=1,
        max_length=1500,
    )

    status: Literal[
        "hypotheses_available",
        "insufficient_evidence",
    ]

    hypotheses: list[Hypothesis] = Field(
        max_length=5,
    )

    next_steps: list[InvestigationStep] = Field(
        max_length=10,
    )

    limitations: list[str] = Field(
        min_length=1,
        max_length=10,
    )


class DiagnosisResult(StrictModel):
    investigation_id: str

    mode: Literal[
        "ai_validated",
        "deterministic_only",
    ]

    deterministic_findings: list[DeterministicFinding]

    diagnosis: GroundedDiagnosis | None = None

    provider: str | None = None

    model: str | None = None

    failure_code: str | None = None
