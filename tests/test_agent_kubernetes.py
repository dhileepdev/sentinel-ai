from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from kubernetes.client.exceptions import ApiException

from sentinel_ai.agent.errors import ToolExecutionError
from sentinel_ai.tools.kubernetes import (
    DeploymentArguments,
    EndpointArguments,
    KubernetesTools,
)


def make_tools():
    tools = KubernetesTools.__new__(KubernetesTools)

    tools.apps = Mock()
    tools.core = Mock()
    tools.discovery = Mock()

    return tools


def test_deployment_availability():
    tools = make_tools()

    tools.apps.read_namespaced_deployment.return_value = SimpleNamespace(
        metadata=SimpleNamespace(
            name="payments",
            generation=2,
        ),
        spec=SimpleNamespace(
            replicas=3,
        ),
        status=SimpleNamespace(
            ready_replicas=1,
            available_replicas=1,
            observed_generation=2,
        ),
    )

    result = tools.get_deployment(
        DeploymentArguments(
            namespace="sentinel-agent",
            name="payments",
        )
    )

    assert result["desired_replicas"] == 3
    assert result["ready_replicas"] == 1


def test_endpoint_readiness_states():
    tools = make_tools()

    endpoint_slice = SimpleNamespace(
        endpoints=[
            SimpleNamespace(conditions=SimpleNamespace(ready=True)),
            SimpleNamespace(conditions=SimpleNamespace(ready=False)),
            SimpleNamespace(conditions=None),
        ]
    )

    tools.discovery.list_namespaced_endpoint_slice.return_value = SimpleNamespace(
        items=[endpoint_slice],
        metadata=SimpleNamespace(_continue=None),
    )

    result = tools.list_service_endpoints(
        EndpointArguments(
            namespace="sentinel-agent",
            service_name="payments",
        )
    )

    assert result["ready_endpoints"] == 1
    assert result["not_ready_endpoints"] == 1
    assert result["unknown_readiness"] == 1
    assert result["truncated"] is False


def test_kubernetes_api_failure():
    tools = make_tools()

    tools.apps.read_namespaced_deployment.side_effect = ApiException(status=403)

    with pytest.raises(ToolExecutionError):
        tools.get_deployment(
            DeploymentArguments(
                namespace="sentinel-agent",
                name="payments",
            )
        )


@pytest.mark.parametrize("endpoints", [None, []])
def test_empty_endpoint_slice(endpoints):
    tools = make_tools()

    tools.discovery.list_namespaced_endpoint_slice.return_value = SimpleNamespace(
        items=[
            SimpleNamespace(
                endpoints=endpoints,
            )
        ],
        metadata=SimpleNamespace(
            _continue=None,
        ),
    )

    result = tools.list_service_endpoints(
        EndpointArguments(
            namespace="sentinel-agent",
            service_name="payments",
        )
    )

    assert result["endpoint_slices"] == 1
    assert result["ready_endpoints"] == 0
    assert result["not_ready_endpoints"] == 0
    assert result["unknown_readiness"] == 0
    assert result["truncated"] is False


@pytest.mark.parametrize("items", [None, []])
def test_no_endpoint_slices(items):
    tools = make_tools()

    tools.discovery.list_namespaced_endpoint_slice.return_value = SimpleNamespace(
        items=items,
        metadata=SimpleNamespace(
            _continue=None,
        ),
    )

    result = tools.list_service_endpoints(
        EndpointArguments(
            namespace="sentinel-agent",
            service_name="payments",
        )
    )

    assert result["endpoint_slices"] == 0
    assert result["ready_endpoints"] == 0
    assert result["not_ready_endpoints"] == 0
    assert result["unknown_readiness"] == 0

@pytest.mark.parametrize(
    "missing_field",
    ["metadata", "spec", "status"],
)
def test_missing_deployment_fields(missing_field):
    tools = make_tools()

    deployment = SimpleNamespace(
        metadata=SimpleNamespace(
            name="payments",
            generation=1,
        ),
        spec=SimpleNamespace(
            replicas=2,
        ),
        status=SimpleNamespace(
            ready_replicas=2,
            available_replicas=2,
            observed_generation=1,
        ),
    )

    setattr(deployment, missing_field, None)

    tools.apps.read_namespaced_deployment.return_value = (
        deployment
    )

    with pytest.raises(ToolExecutionError):
        tools.get_deployment(
            DeploymentArguments(
                namespace="sentinel-agent",
                name="payments",
            )
        )

def test_missing_replica_counts():
    tools = make_tools()

    tools.apps.read_namespaced_deployment.return_value = (
        SimpleNamespace(
            metadata=SimpleNamespace(
                name="payments",
                generation=1,
            ),
            spec=SimpleNamespace(
                replicas=None,
            ),
            status=SimpleNamespace(
                ready_replicas=None,
                available_replicas=None,
                observed_generation=None,
            ),
        )
    )

    result = tools.get_deployment(
        DeploymentArguments(
            namespace="sentinel-agent",
            name="payments",
        )
    )

    assert result["desired_replicas"] == 1
    assert result["ready_replicas"] == 0
    assert result["available_replicas"] == 0
    assert result["observed_generation"] is None

def test_deployment_scaled_to_zero():
    tools = make_tools()

    tools.apps.read_namespaced_deployment.return_value = (
        SimpleNamespace(
            metadata=SimpleNamespace(
                name="payments",
                generation=2,
            ),
            spec=SimpleNamespace(
                replicas=0,
            ),
            status=SimpleNamespace(
                ready_replicas=0,
                available_replicas=0,
                observed_generation=2,
            ),
        )
    )

    result = tools.get_deployment(
        DeploymentArguments(
            namespace="sentinel-agent",
            name="payments",
        )
    )

    assert result["desired_replicas"] == 0
    assert result["ready_replicas"] == 0
    assert result["available_replicas"] == 0
