import random
import time
from collections.abc import Callable

from sentinel_ai.llm.base import LLMProvider
from sentinel_ai.llm.errors import (
    BudgetExceededError,
    GatewayExhaustedError,
    LLMError,
    ProviderRateLimitError,
)
from sentinel_ai.models.llm import (
    GatewayResult,
    LLMRequest,
    ProviderAttempt,
)


class LLMGateway:
    def __init__(
        self,
        providers: list[LLMProvider],
        max_attempts: int = 2,
        attempt_timeout: float = 20.0,
        deadline_seconds: float = 60.0,
        max_input_bytes: int = 32_000,
        base_backoff: float = 0.5,
        max_backoff: float = 4.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        random_uniform: Callable[[float, float], float] = random.uniform,
    ):

        if not providers:
            raise ValueError("At least one provider is required")

        if not 1 <= max_attempts <= 5:
            raise ValueError("max_attempts must be between 1 and 5")

        if (
            attempt_timeout <= 0
            or deadline_seconds <= 0
            or max_input_bytes <= 0
            or base_backoff < 0
            or max_backoff < 0
        ):
            raise ValueError("Invalid gateway configuration")

        self.providers = providers
        self.max_attempts = max_attempts

        self.attempt_timeout = attempt_timeout
        self.deadline_seconds = deadline_seconds
        self.max_input_bytes = max_input_bytes

        self.base_backoff = base_backoff
        self.max_backoff = max_backoff

        self.sleep = sleep
        self.clock = clock
        self.random_uniform = random_uniform

    def close(self) -> None:

        for provider in self.providers:
            provider.close()

    def _validate_budget(
        self,
        request: LLMRequest,
    ) -> None:

        input_bytes = sum(
            len(message.content.encode("utf-8")) for message in request.messages
        )

        if input_bytes > self.max_input_bytes:
            raise BudgetExceededError("Input exceeds configured byte budget")

    def _delay(
        self,
        attempt: int,
        error: LLMError,
    ) -> float:

        ceiling = min(
            self.max_backoff,
            self.base_backoff * (2 ** (attempt - 1)),
        )

        delay = self.random_uniform(
            0,
            ceiling,
        )

        if isinstance(
            error,
            ProviderRateLimitError,
        ):
            if error.retry_after is not None:
                delay = max(
                    delay,
                    error.retry_after,
                )

        return delay

    def generate(
        self,
        request: LLMRequest,
    ) -> GatewayResult:

        self._validate_budget(request)

        deadline = self.clock() + self.deadline_seconds

        attempts: list[ProviderAttempt] = []

        for provider in self.providers:
            for attempt in range(
                1,
                self.max_attempts + 1,
            ):
                remaining = deadline - self.clock()

                if remaining <= 0:
                    raise GatewayExhaustedError(attempts)

                started = self.clock()

                try:
                    response = provider.generate(
                        request,
                        timeout_seconds=min(
                            remaining,
                            self.attempt_timeout,
                        ),
                    )

                except LLMError as exc:
                    attempts.append(
                        ProviderAttempt(
                            provider=provider.name,
                            attempt=attempt,
                            outcome=(
                                "retryable_error"
                                if exc.retryable
                                else "permanent_error"
                            ),
                            error_code=exc.code,
                            latency_ms=(self.clock() - started) * 1000,
                        )
                    )

                    if not exc.retryable or attempt == self.max_attempts:
                        break

                    delay = self._delay(
                        attempt,
                        exc,
                    )

                    remaining = deadline - self.clock()

                    if delay >= remaining:
                        break

                    self.sleep(delay)

                    continue

                attempts.append(
                    ProviderAttempt(
                        provider=provider.name,
                        attempt=attempt,
                        outcome="success",
                        latency_ms=(self.clock() - started) * 1000,
                    )
                )

                if self.clock() >= deadline:
                    raise GatewayExhaustedError(attempts)

                return GatewayResult(
                    request_id=request.request_id,
                    response=response,
                    attempts=attempts,
                )

        raise GatewayExhaustedError(attempts)
