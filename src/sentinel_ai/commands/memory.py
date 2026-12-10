from pathlib import Path

import typer
from kubernetes import config
from kubernetes.config.config_exception import (
    ConfigException,
)

from sentinel_ai.agent.decisions import (
    ScriptedDecisionProvider,
)
from sentinel_ai.agent.executor import ToolExecutor
from sentinel_ai.agent.persistent import (
    PersistentInvestigationAgent,
)
from sentinel_ai.agent.policy import ToolPolicy
from sentinel_ai.agent.registry import ToolRegistry
from sentinel_ai.memory.errors import MemoryErrorBase
from sentinel_ai.memory.sqlite import (
    SQLiteInvestigationRepository,
)
from sentinel_ai.models.agent import (
    InvestigationRequest,
)
from sentinel_ai.tools.kubernetes import (
    KubernetesTools,
)

app = typer.Typer(help="Persistent investigation memory")

DB_PATH = Path(".sentinel/investigations.db")

LAB_NAMESPACE = "sentinel-agent"
LAB_CONTEXT = "kind-sentinel"


def repository():
    return SQLiteInvestigationRepository(DB_PATH)


def build_agent(api_client):
    registry = ToolRegistry()

    KubernetesTools(api_client).register(registry)

    policy = ToolPolicy(
        allowed_namespaces=frozenset(
            {
                LAB_NAMESPACE,
            }
        ),
        allowed_tools=frozenset(
            {
                "get_deployment",
                "list_events",
                "list_service_endpoints",
            }
        ),
    )

    executor = ToolExecutor(
        registry,
        policy,
    )

    return PersistentInvestigationAgent(
        ScriptedDecisionProvider(),
        executor,
        repository(),
    )


@app.command()
def start(
    service: str = typer.Option(
        ...,
        "--service",
        "-s",
    ),
    max_tool_calls: int = typer.Option(
        5,
        min=1,
        max=20,
    ),
):
    try:
        state = repository().create(
            __import_state(
                service,
                max_tool_calls,
            )
        )

        typer.echo(state.model_dump_json(indent=2))

    except (MemoryErrorBase, OSError) as exc:
        typer.echo(
            f"Memory operation failed: {type(exc).__name__}",
            err=True,
        )

        raise typer.Exit(1) from None


def __import_state(
    service: str,
    max_tool_calls: int,
):
    from sentinel_ai.models.memory import (
        InvestigationState,
    )

    return InvestigationState(
        request=InvestigationRequest(
            namespace=LAB_NAMESPACE,
            service_name=service,
            objective=("Investigate service availability"),
        ),
        max_tool_calls=max_tool_calls,
    )


@app.command()
def resume(
    investigation_id: str,
    pause_after: int | None = typer.Option(
        None,
        min=1,
    ),
    recover: bool = typer.Option(
        False,
        "--recover",
        help=(
            "Recover a running checkpoint only after the previous runner has stopped"
        ),
    ),
):
    api_client = None

    try:
        api_client = config.new_client_from_config(context=LAB_CONTEXT)

        agent = build_agent(api_client)

        state = agent.run(
            investigation_id,
            pause_after=pause_after,
            allow_recovery=recover,
        )

        typer.echo(state.model_dump_json(indent=2))

        if state.status not in {
            "completed",
            "paused",
        }:
            raise typer.Exit(2)

    except (
        MemoryErrorBase,
        ConfigException,
        OSError,
    ) as exc:
        typer.echo(
            f"Investigation failed: {type(exc).__name__}",
            err=True,
        )

        raise typer.Exit(1) from None

    finally:
        if api_client is not None:
            api_client.close()


@app.command()
def show(investigation_id: str):
    try:
        state = repository().load(investigation_id)

        typer.echo(state.model_dump_json(indent=2))

    except (MemoryErrorBase, OSError) as exc:
        typer.echo(
            f"Checkpoint lookup failed: {type(exc).__name__}",
            err=True,
        )

        raise typer.Exit(1) from None
