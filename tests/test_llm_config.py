import pytest

from sentinel_ai.llm.config import LLMSettings
from sentinel_ai.llm.factory import (
    build_gateway,
    validate_base_url,
)


def test_default_mock_provider():

    settings = LLMSettings()

    gateway = build_gateway(settings)

    try:
        assert gateway.providers[0].name == "mock"

    finally:
        gateway.close()


def test_mock_cannot_be_real_fallback():

    settings = LLMSettings(
        provider_order=[
            "ollama",
            "mock",
        ]
    )

    with pytest.raises(ValueError):
        build_gateway(settings)


def test_duplicate_providers():

    settings = LLMSettings(
        provider_order=[
            "mock",
            "mock",
        ]
    )

    with pytest.raises(ValueError):
        build_gateway(settings)


def test_missing_credentials():

    settings = LLMSettings(provider_order=["gemini"])

    with pytest.raises(ValueError):
        build_gateway(settings)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://user:password@example.com",
        "https://example.com?token=secret",
        "file:///etc/passwd",
    ],
)
def test_invalid_base_urls(url):

    with pytest.raises(ValueError):
        validate_base_url(url)


def test_local_ollama_allowed():

    validate_base_url(
        "http://localhost:11434",
        allow_local_http=True,
    )
