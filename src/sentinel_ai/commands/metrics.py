import typer

from sentinel_ai.collectors.prometheus import (
    ApplicationMetricsCollector,
    PrometheusClient,
)
from sentinel_ai.diagnostics.slo import (
    assess_availability,
)


def collect_metrics(
    namespace: str = typer.Option(
        ...,
        "--namespace",
        "-n",
    ),
    prometheus_url: str = typer.Option(
        "http://localhost:9090",
        "--prometheus-url",
    ),
    slo: float = typer.Option(
        99.9,
        "--slo",
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
    ),
) -> None:

    prometheus = PrometheusClient(base_url=prometheus_url)

    try:
        collector = ApplicationMetricsCollector(prometheus)

        evidence = collector.collect(namespace=namespace)

        result = evidence.model_dump(mode="json")

        assessment = None

        for metric in evidence.metrics:
            if metric.name != "error_percentage":
                continue

            if len(metric.series) != 1:
                continue

            samples = metric.series[0].samples

            if not samples:
                continue

            value = samples[-1].value

            if value is not None:
                assessment = assess_availability(
                    error_percentage=value,
                    target_availability=slo,
                )

        result["slo_assessment"] = (
            assessment.model_dump(mode="json") if assessment is not None else None
        )

        import json

        typer.echo(
            json.dumps(
                result,
                indent=2,
                allow_nan=False,
            )
        )

        if strict and (evidence.partial or assessment is None):
            raise typer.Exit(code=2)

    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    finally:
        prometheus.close()
