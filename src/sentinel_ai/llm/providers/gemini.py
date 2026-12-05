import re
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


class GeminiProvider(HTTPProvider):
    name = "gemini"

    def __init__(
        self,
        model: str,
        api_key: SecretStr,
        client: httpx.Client | None = None,
    ):
        super().__init__(client)

        if not re.fullmatch(
            r"[A-Za-z0-9._-]+",
            model,
        ):
            raise ValueError("Invalid Gemini model identifier")

        self.model = model
        self.api_key = api_key

        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    def generate(
        self,
        request: LLMRequest,
        *,
        timeout_seconds: float,
    ) -> LLMResponse:

        started = perf_counter()

        system_messages = [
            message.content for message in request.messages if message.role == "system"
        ]

        contents = [
            {
                "role": ("model" if message.role == "assistant" else "user"),
                "parts": [{"text": message.content}],
            }
            for message in request.messages
            if message.role != "system"
        ]

        generation_config = {
            "temperature": request.temperature,
            "maxOutputTokens": (request.max_output_tokens),
        }

        if request.json_mode:
            generation_config["responseMimeType"] = "application/json"

        payload = {
            "contents": contents,
            "generationConfig": generation_config,
        }

        if system_messages:
            payload["systemInstruction"] = {
                "parts": [{"text": "\n".join(system_messages)}]
            }

        data = self.post_json(
            url=(f"{self.base_url}/models/{self.model}:generateContent"),
            payload=payload,
            headers={
                "x-goog-api-key": (self.api_key.get_secret_value()),
            },
            timeout_seconds=timeout_seconds,
        )

        try:
            candidate = data["candidates"][0]

            parts = candidate["content"]["parts"]

            content = "\n".join(
                part["text"]
                for part in parts
                if "text" in part and not part.get("thought", False)
            )

            usage = data.get(
                "usageMetadata",
                {},
            )

            return LLMResponse(
                provider=self.name,
                model=self.model,
                content=content,
                finish_reason=candidate.get("finishReason"),
                usage=TokenUsage(
                    input_tokens=usage.get("promptTokenCount"),
                    output_tokens=usage.get("candidatesTokenCount"),
                ),
                latency_ms=(perf_counter() - started) * 1000,
            )

        except (
            KeyError,
            IndexError,
            TypeError,
            ValidationError,
        ) as exc:
            raise ProviderResponseError("Invalid Gemini response") from exc
