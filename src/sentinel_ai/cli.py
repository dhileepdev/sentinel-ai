import logging

import typer
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from sentinel_ai.collectors.orchestrator import (
    EvidenceOrchestrator,
)
from sentinel_ai.commands.diagnose import diagnose
from sentinel_ai.commands.grounded import (
    grounded_diagnose,
)
from sentinel_ai.commands.investigate import (
    investigate,
)
from sentinel_ai.commands.llm import llm_test
from sentinel_ai.commands.memory import (
    app as memory_app,
)
from sentinel_ai.commands.metrics import collect_metrics

app = typer.Typer(
    name="sentinel",
    help="Evidence-driven Kubernetes SRE Copilot",
    no_args_is_help=True,
)

app.add_typer(
    memory_app,
    name="memory",
)

app.command("metrics")(collect_metrics)
app.command("diagnose")(diagnose)
app.command("llm-test")(llm_test)

app.command("grounded-diagnose")(grounded_diagnose)

app.command("investigate")(investigate)


@app.callback()
def main():
    """Sentinel AI investigation toolkit."""


@app.command()
def collect(
    namespace: str = typer.Option(
        ...,
        "--namespace",
        "-n",
    ),
    context: str = typer.Option(
        ...,
        "--context",
        "-c",
    ),
    include_logs: bool = typer.Option(
        False,
        "--include-logs",
    ),
    max_log_requests: int = typer.Option(
        10,
        "--max-log-requests",
        min=0,
        max=50,
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
    ),
):
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s %(name)s %(message)s",
    )

    orchestrator = None

    try:
        orchestrator = EvidenceOrchestrator(context=context)

        evidence = orchestrator.collect(
            namespace=namespace,
            include_logs=include_logs,
            max_log_requests=max_log_requests,
        )

        typer.echo(evidence.model_dump_json(indent=2))

        if strict and evidence.partial:
            raise typer.Exit(code=2)

    except ApiException as exc:
        typer.echo(
            f"Kubernetes API error: {exc.status}",
            err=True,
        )
        raise typer.Exit(code=1) from exc

    except ConfigException as exc:
        typer.echo(
            "Invalid Kubernetes configuration",
            err=True,
        )
        raise typer.Exit(code=1) from exc

    except HTTPError as exc:
        typer.echo(
            "Kubernetes connection failed",
            err=True,
        )
        raise typer.Exit(code=1) from exc

    finally:
        if orchestrator is not None:
            orchestrator.close()


if __name__ == "__main__":
    app()
