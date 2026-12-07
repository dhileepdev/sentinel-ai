import typer
from kubernetes import config
from kubernetes.config.config_exception import (
    ConfigException,
)

from sentinel_ai.agent.decisions import (
    ScriptedDecisionProvider,
)
from sentinel_ai.agent.executor import ToolExecutor
from sentinel_ai.agent.loop import InvestigationAgent
from sentinel_ai.agent.policy import ToolPolicy
from sentinel_ai.agent.registry import ToolRegistry
from sentinel_ai.models.agent import (
    InvestigationRequest,
)
from sentinel_ai.tools.kubernetes import (
    KubernetesTools,
)


def investigate(
    namespace: str = typer.Option(
        "sentinel-agent",
        "--namespace",
        "-n",
    ),
    context: str = typer.Option(
        "kind-sentinel",
        "--context",
        "-c",
    ),
    service: str = typer.Option(
        ...,
        "--service",
        "-s",
    ),
    max_tool_calls: int = typer.Option(
        5,
        "--max-tool-calls",
        min=1,
        max=20,
    ),
) -> None:

    if context != "kind-sentinel" or namespace != "sentinel-agent":
        typer.echo(
            "Only the isolated Kind lab is supported",
            err=True,
        )

        raise typer.Exit(code=1)

    api_client = None

    try:
        api_client = config.new_client_from_config(context=context)

        registry = ToolRegistry()

        KubernetesTools(api_client).register(registry)

        policy = ToolPolicy(
            allowed_namespaces=frozenset(
                {
                    "sentinel-agent",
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
            registry=registry,
            policy=policy,
        )

        agent = InvestigationAgent(
            provider=ScriptedDecisionProvider(),
            executor=executor,
            max_tool_calls=max_tool_calls,
        )

        request = InvestigationRequest(
            namespace=namespace,
            service_name=service,
            objective=("Investigate service availability"),
        )

        trace = agent.investigate(request)

        typer.echo(trace.model_dump_json(indent=2))

        if trace.status != "completed":
            raise typer.Exit(code=2)

    except ConfigException:
        typer.echo(
            "Kubernetes configuration failed",
            err=True,
        )

        raise typer.Exit(code=1) from None

    finally:
        if api_client is not None:
            api_client.close()
