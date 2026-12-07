from unittest.mock import Mock

from sentinel_ai.agent.executor import ToolExecutor
from sentinel_ai.agent.policy import ToolPolicy
from sentinel_ai.agent.registry import (
    ToolRegistry,
    ToolSpec,
)
from sentinel_ai.models.agent import ToolCall
from sentinel_ai.tools.kubernetes import (
    EventArguments,
)


def setup_executor(max_result_bytes=16384):
    handler = Mock(return_value={"events": []})

    registry = ToolRegistry()

    registry.register(
        ToolSpec(
            name="list_events",
            description="Test tool",
            arguments_model=EventArguments,
            handler=handler,
        )
    )

    policy = ToolPolicy(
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

    executor = ToolExecutor(
        registry,
        policy,
        max_result_bytes=max_result_bytes,
    )

    return executor, handler


def test_successful_execution():
    executor, handler = setup_executor()

    result = executor.execute(
        ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "sentinel-agent",
                "limit": 10,
            },
        )
    )

    assert result.status == "success"
    handler.assert_called_once()


def test_unknown_tool_never_executes():
    executor, handler = setup_executor()

    result = executor.execute(
        ToolCall(
            tool_name="get_secret",
            arguments={
                "namespace": "sentinel-agent",
            },
        )
    )

    assert result.status == "denied"
    assert result.error_code == "unknown_tool"

    handler.assert_not_called()


def test_invalid_arguments_never_execute():
    executor, handler = setup_executor()

    result = executor.execute(
        ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "sentinel-agent",
                "limit": 100000,
            },
        )
    )

    assert result.status == "denied"
    assert result.error_code == "invalid_arguments"

    handler.assert_not_called()


def test_namespace_denied_before_handler():
    executor, handler = setup_executor()

    result = executor.execute(
        ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "production",
            },
        )
    )

    assert result.status == "denied"

    handler.assert_not_called()


def test_unexpected_argument_denied():
    executor, handler = setup_executor()

    result = executor.execute(
        ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "sentinel-agent",
                "command": "unexpected",
            },
        )
    )

    assert result.status == "denied"

    handler.assert_not_called()


def test_result_budget():
    executor, handler = setup_executor(max_result_bytes=10)

    handler.return_value = {"data": "x" * 100}

    result = executor.execute(
        ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "sentinel-agent",
            },
        )
    )

    assert result.status == "error"

    assert result.observations == {}


def test_unexpected_handler_exception():
    executor, handler = setup_executor()

    handler.side_effect = TypeError("Unexpected handler failure")

    result = executor.execute(
        ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "sentinel-agent",
            },
        )
    )

    assert result.status == "error"
    assert result.error_code == "unexpected_tool_error"
    assert result.observations == {}


def test_invalid_tool_result_serialization():
    executor, handler = setup_executor()

    handler.return_value = {
        "invalid": object(),
    }

    result = executor.execute(
        ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "sentinel-agent",
            },
        )
    )

    assert result.status == "error"
    assert result.error_code == "tool_execution_failed"
    assert result.observations == {}
