import pytest

from sentinel_ai.utils.redaction import (
    redact,
    redact_payload,
)


@pytest.mark.parametrize(
    ("raw", "secret"),
    [
        ("password=demo123", "demo123"),
        ("api_key=abc123", "abc123"),
        ("Bearer demo-token", "demo-token"),
        (
            "postgres://admin:demo123@db:5432",
            "demo123",
        ),
        (
            '{"password": "demo123"}',
            "demo123",
        ),
    ],
)
def test_secret_redaction(raw, secret):

    result = redact(raw)

    assert secret not in result
    assert "[REDACTED]" in result


def test_normal_log_preserved():

    raw = "HTTP request completed with status 200"

    assert redact(raw) == raw


def test_nested_payload():

    payload = {
        "password": "demo123",
        "logs": ["Bearer demo-token"],
    }

    result = redact_payload(payload)

    assert result["password"] == "[REDACTED]"
    assert result["logs"] == ["Bearer [REDACTED]"]
