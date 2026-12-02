import re
from typing import Any

PATTERNS = [
    (
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"),
        "Bearer [REDACTED]",
    ),
    (
        re.compile(
            r"""(?i)(\b(?:password|passwd|api[_-]?key|"""
            r"""access[_-]?token|secret)\b["']?\s*"""
            r"""[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s,;}\]]+)"""
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(r"(?i)(://[^:/@\s]+:)[^@\s]+(@)"),
        r"\1[REDACTED]\2",
    ),
]


def redact(text: str) -> str:

    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)

    return text


def redact_payload(value: Any) -> Any:

    if isinstance(value, str):
        return redact(value)

    if isinstance(value, list):
        return [redact_payload(item) for item in value]

    if isinstance(value, dict):
        return {
            key: (
                "[REDACTED]"
                if key.lower()
                in {
                    "password",
                    "passwd",
                    "secret",
                    "api_key",
                    "access_token",
                    "authorization",
                }
                else redact_payload(item)
            )
            for key, item in value.items()
        }

    return value
