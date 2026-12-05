import os
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    SecretStr,
)

ProviderName = Literal[
    "openai",
    "gemini",
    "ollama",
    "mock",
]


class LLMSettings(BaseModel):
    provider_order: list[ProviderName] = Field(
        default_factory=lambda: ["mock"],
        min_length=1,
        max_length=4,
    )

    openai_base_url: str = "https://api.openai.com/v1"

    openai_model: str | None = None
    openai_api_key: SecretStr | None = None

    gemini_model: str | None = None
    gemini_api_key: SecretStr | None = None

    ollama_base_url: str = "http://localhost:11434"

    ollama_model: str | None = None

    max_attempts: int = Field(
        default=2,
        ge=1,
        le=5,
    )

    deadline_seconds: float = Field(
        default=60,
        gt=0,
        le=300,
    )

    max_input_bytes: int = Field(
        default=32_000,
        ge=100,
        le=1_000_000,
    )

    @classmethod
    def from_env(cls) -> "LLMSettings":

        return cls(
            provider_order=[
                item.strip()
                for item in os.getenv(
                    "SENTINEL_LLM_PROVIDERS",
                    "mock",
                ).split(",")
                if item.strip()
            ],
            openai_base_url=os.getenv(
                "OPENAI_BASE_URL",
                "https://api.openai.com/v1",
            ),
            openai_model=os.getenv("OPENAI_MODEL"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            gemini_model=os.getenv("GEMINI_MODEL"),
            gemini_api_key=os.getenv("GEMINI_API_KEY"),
            ollama_base_url=os.getenv(
                "OLLAMA_BASE_URL",
                "http://localhost:11434",
            ),
            ollama_model=os.getenv("OLLAMA_MODEL"),
            max_attempts=int(
                os.getenv(
                    "SENTINEL_LLM_MAX_ATTEMPTS",
                    "2",
                )
            ),
            deadline_seconds=float(
                os.getenv(
                    "SENTINEL_LLM_DEADLINE",
                    "60",
                )
            ),
            max_input_bytes=int(
                os.getenv(
                    "SENTINEL_LLM_MAX_INPUT_BYTES",
                    "32000",
                )
            ),
        )
