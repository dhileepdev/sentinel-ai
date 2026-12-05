import pytest
from pydantic import ValidationError

from sentinel_ai.models.llm import (
    LLMMessage,
    LLMRequest,
    TokenUsage,
)


def test_valid_request():

    request = LLMRequest(
        messages=[
            LLMMessage(
                role="user",
                content="Hello",
            )
        ]
    )

    assert request.max_output_tokens == 1024


def test_empty_messages():

    with pytest.raises(ValidationError):
        LLMRequest(messages=[])


def test_invalid_role():

    with pytest.raises(ValidationError):
        LLMMessage(
            role="invalid",
            content="Hello",
        )


def test_output_token_limit():

    with pytest.raises(ValidationError):
        LLMRequest(
            messages=[
                LLMMessage(
                    role="user",
                    content="Hello",
                )
            ],
            max_output_tokens=100_000,
        )


def test_token_usage():

    usage = TokenUsage(
        input_tokens=100,
        output_tokens=50,
    )

    assert usage.total_tokens == 150


def test_unknown_token_usage():

    usage = TokenUsage()

    assert usage.total_tokens is None
