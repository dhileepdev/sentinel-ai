from time import perf_counter

import httpx
from pydantic import ValidationError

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


class OllamaProvider(HTTPProvider):
    name = "ollama"

    def __init__(
        self,
        base_url: str,
        model: str,
        client: httpx.Client | None = None,
    ):
        super().__init__(client)

        self.base_url = base_url.rstrip("/")
        self.model = model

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
            "stream": False,
            "options": {
                "temperature": (request.temperature),
                "num_predict": (request.max_output_tokens),
            },
        }

        if request.json_mode:
            payload["format"] = "json"

        data = self.post_json(
            url=f"{self.base_url}/api/chat",
            payload=payload,
            headers={},
            timeout_seconds=timeout_seconds,
        )

        try:
            if data.get("done") is not True:
                raise ProviderResponseError("Incomplete Ollama response")

            return LLMResponse(
                provider=self.name,
                model=data.get(
                    "model",
                    self.model,
                ),
                content=data["message"]["content"],
                finish_reason=data.get("done_reason"),
                usage=TokenUsage(
                    input_tokens=data.get("prompt_eval_count"),
                    output_tokens=data.get("eval_count"),
                ),
                latency_ms=(perf_counter() - started) * 1000,
            )

        except (
            KeyError,
            TypeError,
            ValidationError,
        ) as exc:
            raise ProviderResponseError("Invalid Ollama response") from exc
