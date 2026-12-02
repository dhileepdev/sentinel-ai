from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field


class ContainerEvidence(BaseModel):
    name: str
    image: str
    ready: bool
    restart_count: int = Field(ge=0)
    state: str
    reason: str | None = None
    message: str | None = None


class EventEvidence(BaseModel):
    resource: str
    reason: str
    message: str
    count: int = 1
    event_type: str | None = None


class PodEvidence(BaseModel):
    name: str
    namespace: str
    phase: str
    node_name: str | None = None
    containers: list[ContainerEvidence] = Field(default_factory=list)


class IncidentEvidence(BaseModel):
    incident_id: str = Field(default_factory=lambda: str(uuid4()))

    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    cluster_context: str
    namespace: str

    pods: list[PodEvidence] = Field(default_factory=list)

    events: list[EventEvidence] = Field(default_factory=list)
