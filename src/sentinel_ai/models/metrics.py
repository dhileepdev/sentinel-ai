from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, Field


class MetricSample(BaseModel):
    timestamp: datetime
    value: float | None


class MetricSeries(BaseModel):
    labels: dict[str, str] = Field(default_factory=dict)

    samples: list[MetricSample] = Field(default_factory=list)


class MetricEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: str(uuid4()))

    name: str
    query: str
    unit: str

    collected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    series: list[MetricSeries] = Field(default_factory=list)

    warnings: list[str] = Field(default_factory=list)


class MetricCollectionError(BaseModel):
    metric: str
    message: str


class MetricsEvidence(BaseModel):
    namespace: str
    source: str

    metrics: list[MetricEvidence] = Field(default_factory=list)

    errors: list[MetricCollectionError] = Field(default_factory=list)

    partial: bool = False
