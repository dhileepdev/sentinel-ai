import pytest

from sentinel_ai.llm.errors import (
    BudgetExceededError,
    GatewayExhaustedError,
    ProviderAuthenticationError,
    ProviderUnavailableError,
)
from sentinel_ai.llm.gateway import LLMGateway
from sentinel_ai.llm.providers.mock import (
    MockProvider,
)
from sentinel_ai.models.llm import (
    LLMMessage,
    LLMRequest,
)


class FailingProvider(MockProvider):
    name = "failing"

    def __init__(self, error):

        super().__init__()

        self.error = error

    def generate(
        self,
        request,
        *,
        timeout_seconds,
    ):

        self.calls += 1

        raise self.error


class FakeClock:
    def __init__(self):

        self.now = 0.0

    def __call__(self):

        return self.now

    def sleep(self, seconds):

        self.now += seconds


def make_request(content="Test"):

    return LLMRequest(
        messages=[
            LLMMessage(
                role="user",
                content=content,
            )
        ]
    )


def test_success():

    provider = MockProvider()

    gateway = LLMGateway(providers=[provider])

    result = gateway.generate(make_request())

    assert result.response.provider == "mock"
    assert len(result.attempts) == 1


def test_retry_then_fallback():

    primary = FailingProvider(ProviderUnavailableError("Unavailable"))

    fallback = MockProvider()

    gateway = LLMGateway(
        providers=[
            primary,
            fallback,
        ],
        max_attempts=2,
        sleep=lambda seconds: None,
    )

    result = gateway.generate(make_request())

    assert primary.calls == 2
    assert fallback.calls == 1
    assert len(result.attempts) == 3


def test_authentication_not_retried():

    primary = FailingProvider(ProviderAuthenticationError("Invalid credentials"))

    gateway = LLMGateway(
        providers=[
            primary,
            MockProvider(),
        ],
        max_attempts=3,
    )

    gateway.generate(make_request())

    assert primary.calls == 1


def test_all_providers_failed():

    gateway = LLMGateway(
        providers=[FailingProvider(ProviderUnavailableError("Unavailable"))],
        max_attempts=1,
    )

    with pytest.raises(GatewayExhaustedError) as exc:
        gateway.generate(make_request())

    assert len(exc.value.attempts) == 1


def test_input_budget():

    provider = MockProvider()

    gateway = LLMGateway(
        providers=[provider],
        max_input_bytes=10,
    )

    with pytest.raises(BudgetExceededError):
        gateway.generate(make_request("x" * 100))

    assert provider.calls == 0


def test_deadline_limits_backoff():

    clock = FakeClock()

    provider = FailingProvider(ProviderUnavailableError("Unavailable"))

    gateway = LLMGateway(
        providers=[provider],
        max_attempts=3,
        deadline_seconds=0.1,
        base_backoff=1.0,
        clock=clock,
        sleep=clock.sleep,
        random_uniform=lambda low, high: high,
    )

    with pytest.raises(GatewayExhaustedError):
        gateway.generate(make_request())

    assert provider.calls == 1
    assert clock.now == 0
