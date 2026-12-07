from typing import Annotated, Literal
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
)


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )


class ToolCall(StrictModel):
    call_id: str = Field(default_factory=lambda: str(uuid4()))

    tool_name: str = Field(
        min_length=1,
        max_length=100,
    )

    arguments: dict[str, JsonValue]


class ToolResult(StrictModel):
    call_id: str
    tool_name: str

    status: Literal[
        "success",
        "denied",
        "error",
    ]

    observations: dict[str, JsonValue] = Field(default_factory=dict)

    error_code: str | None = None

    duration_ms: int = Field(
        default=0,
        ge=0,
    )


class CallDecision(StrictModel):
    action: Literal["call_tool"]

    tool_call: ToolCall


class StopDecision(StrictModel):
    action: Literal["stop"]

    reason: str = Field(
        min_length=1,
        max_length=500,
    )


AgentDecision = Annotated[
    CallDecision | StopDecision,
    Field(discriminator="action"),
]


class InvestigationRequest(StrictModel):
    investigation_id: str = Field(default_factory=lambda: str(uuid4()))

    namespace: str = Field(
        min_length=1,
        max_length=63,
    )

    service_name: str = Field(
        min_length=1,
        max_length=253,
    )

    objective: str = Field(
        min_length=1,
        max_length=1000,
    )


class InvestigationTrace(StrictModel):
    investigation_id: str

    status: Literal[
        "completed",
        "budget_exhausted",
        "policy_denied",
        "decision_failed",
        "tool_failed",
    ]

    tool_results: list[ToolResult] = Field(default_factory=list)

    termination_reason: str
