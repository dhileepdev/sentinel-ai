from kubernetes import client
from kubernetes.client.exceptions import ApiException
from pydantic import BaseModel, ConfigDict, Field
from urllib3.exceptions import HTTPError

from sentinel_ai.agent.errors import ToolExecutionError
from sentinel_ai.agent.registry import ToolRegistry, ToolSpec


class NamespaceArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    namespace: str = Field(
        min_length=1,
        max_length=63,
        pattern=r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$",
    )


class DeploymentArguments(NamespaceArguments):
    name: str = Field(
        min_length=1,
        max_length=253,
        pattern=r"^[a-z0-9]([-a-z0-9.]*[a-z0-9])?$",
    )


class EventArguments(NamespaceArguments):
    limit: int = Field(
        default=20,
        ge=1,
        le=50,
    )


class EndpointArguments(NamespaceArguments):
    service_name: str = Field(
        min_length=1,
        max_length=63,
        pattern=r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$",
    )


class KubernetesTools:
    def __init__(
        self,
        api_client: client.ApiClient,
    ):
        self.apps = client.AppsV1Api(api_client)
        self.core = client.CoreV1Api(api_client)

        self.discovery = (
            client.DiscoveryV1Api(api_client)
        )

    def get_deployment(
        self,
        arguments: BaseModel,
    ) -> dict:

        if not isinstance(
            arguments,
            DeploymentArguments,
        ):
            raise TypeError(
                "Invalid deployment argument model"
            )

        try:
            deployment = (
                self.apps.read_namespaced_deployment(
                    name=arguments.name,
                    namespace=arguments.namespace,
                    _request_timeout=(3, 10),
                )
            )

        except (ApiException, HTTPError) as exc:
            raise ToolExecutionError(
                "Deployment lookup failed"
            ) from exc

        status = deployment.status
        spec = deployment.spec

        return {
            "name": deployment.metadata.name,
            "desired_replicas": (
                spec.replicas or 0
            ),
            "ready_replicas": (
                status.ready_replicas or 0
            ),
            "available_replicas": (
                status.available_replicas or 0
            ),
            "generation": (
                deployment.metadata.generation
            ),
            "observed_generation": (
                status.observed_generation
            ),
        }

    def list_events(
        self,
        arguments: BaseModel,
    ) -> dict:

        if not isinstance(
            arguments,
            EventArguments,
        ):
            raise TypeError(
                "Invalid event argument model"
            )

        try:
            response = (
                self.core.list_namespaced_event(
                    namespace=arguments.namespace,
                    limit=arguments.limit,
                    _request_timeout=(3, 10),
                )
            )

        except (ApiException, HTTPError) as exc:
            raise ToolExecutionError(
                "Event collection failed"
            ) from exc

        observations = []

        for event in response.items:
            involved = event.involved_object

            observations.append({
                "reason": event.reason,
                "type": event.type,
                "resource_kind": (
                    involved.kind
                    if involved else None
                ),
                "resource_name": (
                    involved.name
                    if involved else None
                ),
                "count": event.count,
            })

        return {
            "events": observations,
            "truncated": bool(
                response.metadata
                and response.metadata._continue
            ),
        }

    def list_service_endpoints(
        self,
        arguments: BaseModel,
    ) -> dict:

        if not isinstance(
            arguments,
            EndpointArguments,
        ):
            raise TypeError(
                "Invalid endpoint argument model"
            )

        try:
            response = (
                self.discovery
                .list_namespaced_endpoint_slice(
                    namespace=arguments.namespace,
                    label_selector=(
                        "kubernetes.io/service-name="
                        f"{arguments.service_name}"
                    ),
                    limit=50,
                    _request_timeout=(3, 10),
                )
            )

        except (ApiException, HTTPError) as exc:
            raise ToolExecutionError(
                "Endpoint collection failed"
            ) from exc

        ready = 0
        not_ready = 0
        unknown = 0

        endpoint_slices = response.items or []

        for endpoint_slice in endpoint_slices:
            for endpoint in endpoint_slice.endpoints or []:

                conditions = endpoint.conditions

                if (
                    conditions is None
                    or conditions.ready is None
                ):
                    unknown += 1

                elif conditions.ready:
                    ready += 1

                else:
                    not_ready += 1

        return {
            "service_name": (
                arguments.service_name
            ),
            "endpoint_slices": len(
                endpoint_slices
            ),
            "ready_endpoints": ready,
            "not_ready_endpoints": not_ready,
            "unknown_readiness": unknown,
            "truncated": bool(
                response.metadata
                and response.metadata._continue
            ),
        }

    def register(
        self,
        registry: ToolRegistry,
    ) -> None:

        registry.register(
            ToolSpec(
                name="get_deployment",
                description=(
                    "Inspect deployment replica availability"
                ),
                arguments_model=DeploymentArguments,
                handler=self.get_deployment,
            )
        )

        registry.register(
            ToolSpec(
                name="list_events",
                description=(
                    "Inspect bounded namespace events"
                ),
                arguments_model=EventArguments,
                handler=self.list_events,
            )
        )

        registry.register(
            ToolSpec(
                name="list_service_endpoints",
                description=(
                    "Inspect service endpoint readiness"
                ),
                arguments_model=EndpointArguments,
                handler=self.list_service_endpoints,
            )
        )
