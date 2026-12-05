from typing import Any

import httpx

from sentinel_ai.llm.errors import (
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)


def parse_retry_after(
    value: str | None,
) -> float | None:

    if value is None:
        return None

    try:
        seconds = float(value)

        if 0 <= seconds < float("inf"):
            return seconds

    except ValueError:
        pass

    return None


class HTTPProvider:
    def __init__(
        self,
        client: httpx.Client | None = None,
    ):
        self._owns_client = client is None

        self.client = (
            client
            if client is not None
            else httpx.Client(
                follow_redirects=False,
            )
        )

    def close(self) -> None:

        if self._owns_client:
            self.client.close()

    def post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str],
        timeout_seconds: float,
    ) -> dict[str, Any]:

        try:
            response = self.client.post(
                url,
                json=payload,
                headers=headers,
                timeout=httpx.Timeout(
                    timeout_seconds,
                    connect=min(
                        timeout_seconds,
                        5.0,
                    ),
                ),
            )

        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("Provider request timed out") from exc

        except httpx.RequestError as exc:
            raise ProviderUnavailableError("Provider connection failed") from exc

        status = response.status_code

        if status in {401, 403}:
            raise ProviderAuthenticationError("Provider authentication failed")

        if status == 429:
            raise ProviderRateLimitError(
                "Provider rate limit exceeded",
                retry_after=parse_retry_after(response.headers.get("Retry-After")),
            )

        if status == 408 or 500 <= status < 600:
            raise ProviderUnavailableError(f"Provider returned HTTP {status}")

        if not 200 <= status < 300:
            raise ProviderRequestError(f"Provider returned HTTP {status}")

        try:
            data = response.json()

        except ValueError as exc:
            raise ProviderResponseError("Provider returned invalid JSON") from exc

        if not isinstance(data, dict):
            raise ProviderResponseError("Unexpected response structure")

        return data
