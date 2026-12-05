from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class LLMMessage(BaseModel):
    role: Literal[
        "system",
        "user",
        "assistant",
    ]

    content: str = Field(
        min_length=1,
        max_length=100_000,
    )


class LLMRequest(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid4()))

    messages: list[LLMMessage] = Field(
        min_length=1,
        max_length=50,
    )

    temperature: float = Field(
        default=0.1,
        ge=0,
        le=1,
    )

    max_output_tokens: int = Field(
        default=1024,
        ge=1,
        le=4096,
    )

    json_mode: bool = False


class TokenUsage(BaseModel):
    input_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    output_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    @property
    def total_tokens(self) -> int | None:

        if self.input_tokens is None or self.output_tokens is None:
            return None

        return self.input_tokens + self.output_tokens


class LLMResponse(BaseModel):
    provider: str
    model: str

    content: str = Field(
        min_length=1,
        max_length=100_000,
    )

    usage: TokenUsage = Field(default_factory=TokenUsage)

    finish_reason: str | None = None

    latency_ms: float = Field(
        default=0,
        ge=0,
    )


class ProviderAttempt(BaseModel):
    provider: str
    attempt: int

    outcome: Literal[
        "success",
        "retryable_error",
        "permanent_error",
    ]

    error_code: str | None = None

    latency_ms: float = Field(
        default=0,
        ge=0,
    )


class GatewayResult(BaseModel):
    request_id: str
    response: LLMResponse

    attempts: list[ProviderAttempt] = Field(default_factory=list)
