from datetime import UTC, datetime, timedelta

import httpx
import pytest

from sentinel_ai.collectors.prometheus import (
    ApplicationMetricsCollector,
    PrometheusClient,
    PrometheusError,
)


def make_client(payload):

    def handler(request):
        return httpx.Response(
            status_code=200,
            json=payload,
        )

    transport = httpx.MockTransport(handler)

    return PrometheusClient(
        base_url="http://prometheus.test",
        http_client=httpx.Client(transport=transport),
    )


def test_instant_query():

    prometheus = make_client(
        {
            "status": "success",
            "data": {
                "resultType": "vector",
                "result": [
                    {
                        "metric": {},
                        "value": [1700000000, "25.0"],
                    }
                ],
            },
        }
    )

    evidence = prometheus.query(
        name="error_percentage",
        query="test_query",
        unit="percent",
    )

    assert evidence.name == "error_percentage"
    assert evidence.series[0].samples[0].value == 25.0


@pytest.mark.parametrize(
    "raw_value",
    ["NaN", "+Inf", "-Inf"],
)
def test_nonfinite_values(raw_value):

    prometheus = make_client(
        {
            "status": "success",
            "data": {
                "resultType": "vector",
                "result": [
                    {
                        "metric": {},
                        "value": [1700000000, raw_value],
                    }
                ],
            },
        }
    )

    evidence = prometheus.query(
        name="test",
        query="test_query",
        unit="percent",
    )

    assert evidence.series[0].samples[0].value is None


def test_range_query():

    prometheus = make_client(
        {
            "status": "success",
            "data": {
                "resultType": "matrix",
                "result": [
                    {
                        "metric": {"service": "payment"},
                        "values": [
                            [1700000000, "1.0"],
                            [1700000015, "2.0"],
                        ],
                    }
                ],
            },
        }
    )

    start = datetime.now(UTC)

    evidence = prometheus.query_range(
        name="request_rate",
        query="test_query",
        unit="requests/second",
        start=start,
        end=start + timedelta(minutes=5),
    )

    assert len(evidence.series[0].samples) == 2


def test_query_failure():

    prometheus = make_client(
        {
            "status": "error",
            "errorType": "bad_data",
        }
    )

    with pytest.raises(PrometheusError):
        prometheus.query(
            name="test",
            query="invalid",
            unit="unknown",
        )


def test_partial_collection():

    prometheus = make_client(
        {
            "status": "error",
        }
    )

    collector = ApplicationMetricsCollector(prometheus)

    result = collector.collect(namespace="sentinel-observe")

    assert result.partial is True
    assert len(result.errors) == 3


def test_invalid_namespace():

    with pytest.raises(ValueError):
        ApplicationMetricsCollector.queries('invalid"namespace')


def test_empty_result():

    prometheus = make_client(
        {
            "status": "success",
            "data": {
                "resultType": "vector",
                "result": [],
            },
        }
    )

    evidence = prometheus.query(
        name="test",
        query="test_query",
        unit="unknown",
    )

    assert evidence.series == []
