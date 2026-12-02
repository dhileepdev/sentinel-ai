import typer

from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from sentinel_ai.collectors.kubernetes import (
    KubernetesCollector,
)

app = typer.Typer(
    name="sentinel",
    help="Evidence-driven Kubernetes SRE Copilot",
    no_args_is_help=True,
)


@app.callback()
def main():
    """Sentinel AI investigation toolkit."""


@app.command()
def collect(
    namespace: str = typer.Option(..., "--namespace", "-n"),
    context: str = typer.Option(..., "--context", "-c"),
):

    try:
        collector = KubernetesCollector(context=context)

        evidence = collector.collect(namespace)

        typer.echo(evidence.model_dump_json(indent=2))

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
            "Kubernetes API connection failed",
            err=True,
        )
        raise typer.Exit(code=1) from exc


if __name__ == "__main__":
    app()
