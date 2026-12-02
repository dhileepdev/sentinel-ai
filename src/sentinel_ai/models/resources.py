from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class OwnerReference(BaseModel):
    uid: str
    kind: str
    name: str
    controller: bool = False


class ResourceEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: str(uuid4()))

    uid: str | None = None
    kind: str
    name: str
    namespace: str

    owners: list[OwnerReference] = Field(default_factory=list)

    attributes: dict[str, Any] = Field(default_factory=dict)


class LogEvidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: str(uuid4()))

    namespace: str
    pod: str
    container: str
    previous: bool = False
    content: str


class CollectionError(BaseModel):
    source: str
    message: str
    status_code: int | None = None
