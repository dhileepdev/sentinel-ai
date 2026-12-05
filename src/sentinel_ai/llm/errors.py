from sentinel_ai.models.llm import ProviderAttempt


class LLMError(Exception):
    code = "llm_error"
    retryable = False


class ProviderTimeoutError(LLMError):
    code = "timeout"
    retryable = True


class ProviderUnavailableError(LLMError):
    code = "unavailable"
    retryable = True


class ProviderRateLimitError(LLMError):
    code = "rate_limited"
    retryable = True

    def __init__(
        self,
        message: str,
        retry_after: float | None = None,
    ):
        super().__init__(message)

        self.retry_after = retry_after


class ProviderAuthenticationError(LLMError):
    code = "authentication_failed"


class ProviderRequestError(LLMError):
    code = "invalid_request"


class ProviderResponseError(LLMError):
    code = "invalid_response"


class BudgetExceededError(LLMError):
    code = "budget_exceeded"


class GatewayExhaustedError(LLMError):
    code = "providers_exhausted"

    def __init__(
        self,
        attempts: list[ProviderAttempt],
    ):
        super().__init__("No LLM provider completed the request")

        self.attempts = attempts
