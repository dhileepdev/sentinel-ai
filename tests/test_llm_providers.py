import httpx
import pytest
from pydantic import SecretStr

from sentinel_ai.llm.errors import (
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderUnavailableError,
)
from sentinel_ai.llm.providers.gemini import (
    GeminiProvider,
)
from sentinel_ai.llm.providers.ollama import (
    OllamaProvider,
)
from sentinel_ai.llm.providers.openai import (
    OpenAICompatibleProvider,
)
from sentinel_ai.models.llm import (
    LLMMessage,
    LLMRequest,
)


def make_request():

    return LLMRequest(
        messages=[
            LLMMessage(
                role="user",
                content="Test",
            )
        ]
    )


def make_client(
    payload,
    status=200,
    headers=None,
):

    def handler(request):

        return httpx.Response(
            status_code=status,
            json=payload,
            headers=headers,
        )

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_openai_response():

    with make_client(
        {
            "model": "test-model",
            "choices": [
                {
                    "message": {"content": "hello"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 5,
            },
        }
    ) as client:
        provider = OpenAICompatibleProvider(
            base_url="https://example.test/v1",
            model="test-model",
            api_key=SecretStr("fake-key"),
            client=client,
        )

        result = provider.generate(
            make_request(),
            timeout_seconds=5,
        )

        assert result.content == "hello"
        assert result.usage.total_tokens == 15


def test_gemini_response():

    with make_client(
        {
            "candidates": [
                {
                    "content": {"parts": [{"text": "hello"}]},
                    "finishReason": "STOP",
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 10,
                "candidatesTokenCount": 5,
            },
        }
    ) as client:
        provider = GeminiProvider(
            model="test-model",
            api_key=SecretStr("fake-key"),
            client=client,
        )

        result = provider.generate(
            make_request(),
            timeout_seconds=5,
        )

        assert result.provider == "gemini"
        assert result.content == "hello"


def test_ollama_response():

    with make_client(
        {
            "model": "test-model",
            "message": {"content": "hello"},
            "done": True,
            "prompt_eval_count": 10,
            "eval_count": 5,
        }
    ) as client:
        provider = OllamaProvider(
            base_url="http://localhost:11434",
            model="test-model",
            client=client,
        )

        result = provider.generate(
            make_request(),
            timeout_seconds=5,
        )

        assert result.provider == "ollama"
        assert result.usage.total_tokens == 15


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, ProviderAuthenticationError),
        (403, ProviderAuthenticationError),
        (429, ProviderRateLimitError),
        (503, ProviderUnavailableError),
    ],
)
def test_http_error_mapping(status, error):

    with make_client(
        {},
        status=status,
    ) as client:
        provider = OpenAICompatibleProvider(
            base_url="https://example.test/v1",
            model="test",
            api_key=SecretStr("fake"),
            client=client,
        )

        with pytest.raises(error):
            provider.generate(
                make_request(),
                timeout_seconds=5,
            )


def test_malformed_response():

    with make_client({}) as client:
        provider = OllamaProvider(
            base_url="http://localhost:11434",
            model="test",
            client=client,
        )

        with pytest.raises(ProviderResponseError):
            provider.generate(
                make_request(),
                timeout_seconds=5,
            )
