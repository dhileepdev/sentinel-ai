import math
import re
from datetime import UTC, datetime
from typing import Any

import httpx

from sentinel_ai.models.metrics import (
    MetricCollectionError,
    MetricEvidence,
    MetricSample,
    MetricSeries,
    MetricsEvidence,
)


class PrometheusError(Exception):
    pass


class PrometheusClient:
    def __init__(
        self,
        base_url: str,
        http_client: httpx.Client | None = None,
    ):
        self.base_url = base_url.rstrip("/")

        self._owns_client = http_client is None

        self.http = (
            http_client
            if http_client is not None
            else httpx.Client(
                timeout=httpx.Timeout(
                    15.0,
                    connect=5.0,
                ),
                follow_redirects=False,
            )
        )

    def close(self) -> None:
        if self._owns_client:
            self.http.close()

    def _request(
        self,
        endpoint: str,
        params: dict[str, Any],
    ) -> dict[str, Any]:

        try:
            response = self.http.get(
                f"{self.base_url}/api/v1/{endpoint}",
                params=params,
            )

            response.raise_for_status()

        except httpx.HTTPError as exc:
            raise PrometheusError("Prometheus HTTP request failed") from exc

        try:
            payload = response.json()

        except ValueError as exc:
            raise PrometheusError("Invalid Prometheus JSON response") from exc

        if not isinstance(payload, dict):
            raise PrometheusError("Unexpected Prometheus response")

        if payload.get("status") != "success":
            raise PrometheusError("Prometheus query execution failed")

        return payload

    @staticmethod
    def _sample(
        raw: list[Any],
    ) -> MetricSample:

        timestamp = datetime.fromtimestamp(
            float(raw[0]),
            tz=UTC,
        )

        value = float(raw[1])

        return MetricSample(
            timestamp=timestamp,
            value=value if math.isfinite(value) else None,
        )

    def _normalize(
        self,
        payload: dict[str, Any],
        name: str,
        query: str,
        unit: str,
    ) -> MetricEvidence:

        data = payload.get("data", {})
        result_type = data.get("resultType")

        if result_type not in {"vector", "matrix"}:
            raise PrometheusError(f"Unsupported result type: {result_type}")

        series = []

        try:
            for item in data.get("result", []):
                raw_samples = (
                    [item["value"]] if result_type == "vector" else item["values"]
                )

                series.append(
                    MetricSeries(
                        labels=item.get("metric", {}),
                        samples=[self._sample(sample) for sample in raw_samples],
                    )
                )

        except (KeyError, ValueError, TypeError, IndexError) as exc:
            raise PrometheusError("Malformed metric series") from exc

        return MetricEvidence(
            name=name,
            query=query,
            unit=unit,
            series=series,
            warnings=payload.get("warnings") or [],
        )

    def query(
        self,
        name: str,
        query: str,
        unit: str,
        timestamp: datetime | None = None,
    ) -> MetricEvidence:

        params: dict[str, Any] = {
            "query": query,
            "timeout": "10s",
        }

        if timestamp is not None:
            params["time"] = timestamp.timestamp()

        payload = self._request(
            "query",
            params,
        )

        return self._normalize(
            payload,
            name,
            query,
            unit,
        )

    def query_range(
        self,
        name: str,
        query: str,
        unit: str,
        start: datetime,
        end: datetime,
        step: int = 15,
    ) -> MetricEvidence:

        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("Range timestamps must be timezone-aware")

        if end <= start:
            raise ValueError("End must be after start")

        if step < 15:
            raise ValueError("Minimum query step is 15 seconds")

        duration = (end - start).total_seconds()

        if duration / step > 1000:
            raise ValueError("Query exceeds sample budget")

        payload = self._request(
            "query_range",
            {
                "query": query,
                "start": start.timestamp(),
                "end": end.timestamp(),
                "step": step,
                "timeout": "10s",
            },
        )

        return self._normalize(
            payload,
            name,
            query,
            unit,
        )


class ApplicationMetricsCollector:
    def __init__(
        self,
        prometheus: PrometheusClient,
    ):
        self.prometheus = prometheus

    @staticmethod
    def queries(
        namespace: str,
    ) -> dict[str, tuple[str, str]]:

        if not re.fullmatch(
            r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",
            namespace,
        ):
            raise ValueError("Invalid Kubernetes namespace")

        selector = f'namespace="{namespace}"'

        total = f"sum(rate(payment_http_requests_total{{{selector}}}[2m]))"

        errors = (
            f'sum(rate(payment_http_requests_total{{{selector},status=~"5.."}}[2m]))'
        )

        latency = (
            "histogram_quantile(0.95, "
            "sum by (le) (rate("
            "payment_http_request_duration_seconds_bucket"
            f"{{{selector}}}[2m])))"
        )

        return {
            "request_rate": (
                total,
                "requests/second",
            ),
            "error_percentage": (
                f"100 * ({errors} or vector(0)) / {total}",
                "percent",
            ),
            "p95_latency": (
                latency,
                "seconds",
            ),
        }

    def collect(
        self,
        namespace: str,
    ) -> MetricsEvidence:

        evidence = MetricsEvidence(
            namespace=namespace,
            source="prometheus",
        )

        evaluation_time = datetime.now(UTC)

        for name, (query, unit) in self.queries(namespace).items():
            try:
                metric = self.prometheus.query(
                    name=name,
                    query=query,
                    unit=unit,
                    timestamp=evaluation_time,
                )

                evidence.metrics.append(metric)

            except PrometheusError as exc:
                evidence.partial = True

                evidence.errors.append(
                    MetricCollectionError(
                        metric=name,
                        message=str(exc),
                    )
                )

        return evidence
