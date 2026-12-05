from typing import Protocol

from sentinel_ai.models.llm import (
    LLMRequest,
    LLMResponse,
)


class LLMProvider(Protocol):
    name: str
    model: str

    def generate(
        self,
        request: LLMRequest,
        *,
        timeout_seconds: float,
    ) -> LLMResponse: ...

    def close(self) -> None: ...
