from urllib.parse import urlsplit

from sentinel_ai.llm.base import LLMProvider
from sentinel_ai.llm.config import LLMSettings
from sentinel_ai.llm.gateway import LLMGateway
from sentinel_ai.llm.providers.gemini import (
    GeminiProvider,
)
from sentinel_ai.llm.providers.mock import (
    MockProvider,
)
from sentinel_ai.llm.providers.ollama import (
    OllamaProvider,
)
from sentinel_ai.llm.providers.openai import (
    OpenAICompatibleProvider,
)


def validate_base_url(
    url: str,
    *,
    allow_local_http: bool = False,
) -> None:

    parsed = urlsplit(url)

    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Invalid provider base URL")

    if parsed.scheme == "https":
        return

    if (
        allow_local_http
        and parsed.scheme == "http"
        and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        return

    raise ValueError("Provider requires HTTPS or approved local HTTP")


def build_gateway(
    settings: LLMSettings,
) -> LLMGateway:

    order = settings.provider_order

    if len(order) != len(set(order)):
        raise ValueError("Duplicate providers configured")

    if "mock" in order and len(order) > 1:
        raise ValueError("Mock provider must run in isolation")

    providers: list[LLMProvider] = []

    try:
        for name in order:
            if name == "mock":
                providers.append(MockProvider())

            elif name == "openai":
                if (
                    not settings.openai_model
                    or not settings.openai_api_key
                    or not settings.openai_api_key.get_secret_value()
                ):
                    raise ValueError("OpenAI configuration incomplete")

                validate_base_url(settings.openai_base_url)

                providers.append(
                    OpenAICompatibleProvider(
                        base_url=(settings.openai_base_url),
                        model=settings.openai_model,
                        api_key=(settings.openai_api_key),
                    )
                )

            elif name == "gemini":
                if (
                    not settings.gemini_model
                    or not settings.gemini_api_key
                    or not settings.gemini_api_key.get_secret_value()
                ):
                    raise ValueError("Gemini configuration incomplete")

                providers.append(
                    GeminiProvider(
                        model=settings.gemini_model,
                        api_key=(settings.gemini_api_key),
                    )
                )

            elif name == "ollama":
                if not settings.ollama_model:
                    raise ValueError("Ollama model not configured")

                validate_base_url(
                    settings.ollama_base_url,
                    allow_local_http=True,
                )

                providers.append(
                    OllamaProvider(
                        base_url=(settings.ollama_base_url),
                        model=settings.ollama_model,
                    )
                )

        return LLMGateway(
            providers=providers,
            max_attempts=settings.max_attempts,
            deadline_seconds=(settings.deadline_seconds),
            max_input_bytes=(settings.max_input_bytes),
        )

    except Exception:
        for provider in providers:
            provider.close()

        raise
