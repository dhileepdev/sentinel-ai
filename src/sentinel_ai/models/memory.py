import hashlib
import json
from datetime import UTC, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from sentinel_ai.models.agent import (
    InvestigationRequest,
    ToolCall,
    ToolResult,
)

InvestigationStatus = Literal[
    "created",
    "running",
    "paused",
    "completed",
    "failed",
    "denied",
    "budget_exhausted",
]


TERMINAL_STATES = frozenset(
    {
        "completed",
        "failed",
        "denied",
        "budget_exhausted",
    }
)


def utc_now() -> datetime:
    return datetime.now(UTC)


def call_fingerprint(call: ToolCall) -> str:
    payload = json.dumps(
        {
            "tool": call.tool_name,
            "arguments": call.arguments,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class StoredObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")

    result: ToolResult

    collected_at: datetime = Field(default_factory=utc_now)


class InvestigationState(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
    )

    schema_version: Literal[1] = 1

    request: InvestigationRequest

    status: InvestigationStatus = "created"

    revision: int = Field(
        default=0,
        ge=0,
    )

    max_tool_calls: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    observations: list[StoredObservation] = Field(default_factory=list)

    pending_call: ToolCall | None = None

    termination_reason: str | None = None

    created_at: datetime = Field(default_factory=utc_now)

    updated_at: datetime = Field(default_factory=utc_now)

    @property
    def investigation_id(self) -> str:
        return self.request.investigation_id

    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL_STATES

    @property
    def remaining_calls(self) -> int:
        return self.max_tool_calls - len(self.observations)

    @model_validator(mode="after")
    def validate_state(self):
        fingerprints = [item.fingerprint for item in self.observations]

        if len(fingerprints) != len(set(fingerprints)):
            raise ValueError("Duplicate observation fingerprints")

        if len(self.observations) > self.max_tool_calls:
            raise ValueError("Investigation budget exceeded")

        if self.pending_call is not None:
            if self.status not in {
                "running",
                "paused",
            }:
                raise ValueError("Pending call in invalid state")

            if self.remaining_calls <= 0:
                raise ValueError("Pending call exceeds budget")

            if call_fingerprint(self.pending_call) in fingerprints:
                raise ValueError("Pending call already completed")

        return self
