from time import perf_counter

import httpx
from pydantic import SecretStr, ValidationError

from sentinel_ai.llm.errors import (
    ProviderResponseError,
)
from sentinel_ai.llm.providers.http import (
    HTTPProvider,
)
from sentinel_ai.models.llm import (
    LLMRequest,
    LLMResponse,
    TokenUsage,
)


class OpenAICompatibleProvider(HTTPProvider):
    name = "openai"

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: SecretStr,
        client: httpx.Client | None = None,
    ):
        super().__init__(client)

        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def generate(
        self,
        request: LLMRequest,
        *,
        timeout_seconds: float,
    ) -> LLMResponse:

        started = perf_counter()

        payload = {
            "model": self.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_output_tokens,
        }

        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}

        data = self.post_json(
            url=(f"{self.base_url}/chat/completions"),
            payload=payload,
            headers={
                "Authorization": ("Bearer " + self.api_key.get_secret_value()),
            },
            timeout_seconds=timeout_seconds,
        )

        try:
            choice = data["choices"][0]

            usage = data.get("usage") or {}

            return LLMResponse(
                provider=self.name,
                model=data.get(
                    "model",
                    self.model,
                ),
                content=choice["message"]["content"],
                finish_reason=choice.get("finish_reason"),
                usage=TokenUsage(
                    input_tokens=usage.get("prompt_tokens"),
                    output_tokens=usage.get("completion_tokens"),
                ),
                latency_ms=(perf_counter() - started) * 1000,
            )

        except (
            KeyError,
            IndexError,
            TypeError,
            ValidationError,
        ) as exc:
            raise ProviderResponseError("Invalid chat completion response") from exc
