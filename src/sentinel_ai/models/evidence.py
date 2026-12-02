from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, Field

from sentinel_ai.models.resources import (
    CollectionError,
    LogEvidence,
    OwnerReference,
    ResourceEvidence,
)


class ContainerEvidence(BaseModel):
    name: str
    image: str
    ready: bool
    restart_count: int = Field(ge=0)
    state: str
    reason: str | None = None
    message: str | None = None

    last_termination_reason: str | None = None
    last_exit_code: int | None = None


class EventEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: str(uuid4()))

    resource: str
    resource_uid: str | None = None
    reason: str
    message: str
    count: int = 1
    event_type: str | None = None


class PodEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: str(uuid4()))

    uid: str | None = None
    name: str
    namespace: str
    phase: str
    node_name: str | None = None

    owners: list[OwnerReference] = Field(default_factory=list)

    labels: dict[str, str] = Field(default_factory=dict)

    containers: list[ContainerEvidence] = Field(default_factory=list)


class IncidentEvidence(BaseModel):
    incident_id: str = Field(default_factory=lambda: str(uuid4()))

    collected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    cluster_context: str
    namespace: str

    pods: list[PodEvidence] = Field(default_factory=list)

    events: list[EventEvidence] = Field(default_factory=list)

    resources: list[ResourceEvidence] = Field(default_factory=list)

    logs: list[LogEvidence] = Field(default_factory=list)

    errors: list[CollectionError] = Field(default_factory=list)

    partial: bool = False
