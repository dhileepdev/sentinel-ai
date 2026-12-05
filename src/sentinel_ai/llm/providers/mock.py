from sentinel_ai.models.llm import (
    LLMRequest,
    LLMResponse,
    TokenUsage,
)


class MockProvider:
    name = "mock"
    model = "sentinel-test-model"

    def __init__(
        self,
        content: str = '{"status":"ok"}',
    ):
        self.content = content
        self.calls = 0

    def generate(
        self,
        request: LLMRequest,
        *,
        timeout_seconds: float,
    ) -> LLMResponse:

        self.calls += 1

        return LLMResponse(
            provider=self.name,
            model=self.model,
            content=self.content,
            usage=TokenUsage(
                input_tokens=10,
                output_tokens=5,
            ),
            finish_reason="stop",
        )

    def close(self) -> None:
        pass
