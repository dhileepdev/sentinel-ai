import pytest

from sentinel_ai.agent.errors import PolicyDeniedError
from sentinel_ai.agent.policy import ToolPolicy
from sentinel_ai.agent.registry import ToolSpec
from sentinel_ai.tools.kubernetes import (
    NamespaceArguments,
)


def make_spec(read_only=True):
    return ToolSpec(
        name="list_events",
        description="Test tool",
        arguments_model=NamespaceArguments,
        handler=lambda args: {},
        read_only=read_only,
    )


def make_policy():
    return ToolPolicy(
        allowed_namespaces=frozenset(
            {
                "sentinel-agent",
            }
        ),
        allowed_tools=frozenset(
            {
                "list_events",
            }
        ),
    )


def test_authorized_namespace():
    make_policy().authorize(
        make_spec(),
        NamespaceArguments(namespace="sentinel-agent"),
    )


def test_cross_namespace_denied():
    with pytest.raises(PolicyDeniedError):
        make_policy().authorize(
            make_spec(),
            NamespaceArguments(namespace="kube-system"),
        )


def test_mutating_tool_denied():
    with pytest.raises(PolicyDeniedError):
        make_policy().authorize(
            make_spec(read_only=False),
            NamespaceArguments(namespace="sentinel-agent"),
        )


def test_unapproved_tool_denied():
    policy = ToolPolicy(
        allowed_namespaces=frozenset(
            {
                "sentinel-agent",
            }
        ),
        allowed_tools=frozenset(),
    )

    with pytest.raises(PolicyDeniedError):
        policy.authorize(
            make_spec(),
            NamespaceArguments(namespace="sentinel-agent"),
        )
