from unittest.mock import Mock

import pytest
from pydantic import TypeAdapter, ValidationError

from sentinel_ai.agent.decisions import (
    ScriptedDecisionProvider,
)
from sentinel_ai.agent.loop import InvestigationAgent
from sentinel_ai.models.agent import (
    AgentDecision,
    CallDecision,
    InvestigationRequest,
    StopDecision,
    ToolCall,
    ToolResult,
)


def request():
    return InvestigationRequest(
        namespace="sentinel-agent",
        service_name="payments",
        objective="Investigate availability",
    )


def successful_result(call):
    observations = {}

    if call.tool_name == "get_deployment":
        observations = {
            "desired_replicas": 3,
            "ready_replicas": 3,
        }

    return ToolResult(
        call_id=call.call_id,
        tool_name=call.tool_name,
        status="success",
        observations=observations,
    )


def test_healthy_deployment_path():
    executor = Mock()

    executor.execute.side_effect = successful_result

    agent = InvestigationAgent(
        ScriptedDecisionProvider(),
        executor,
    )

    trace = agent.investigate(request())

    assert trace.status == "completed"

    assert [result.tool_name for result in trace.tool_results] == [
        "get_deployment",
        "list_service_endpoints",
    ]


def test_degraded_deployment_collects_events():
    executor = Mock()

    def degraded_result(call):
        result = successful_result(call)

        if call.tool_name == "get_deployment":
            result.observations["ready_replicas"] = 1

        return result

    executor.execute.side_effect = degraded_result

    agent = InvestigationAgent(
        ScriptedDecisionProvider(),
        executor,
    )

    trace = agent.investigate(request())

    assert trace.status == "completed"

    assert [result.tool_name for result in trace.tool_results] == [
        "get_deployment",
        "list_events",
        "list_service_endpoints",
    ]


def test_budget_exhaustion():
    executor = Mock()

    executor.execute.side_effect = successful_result

    agent = InvestigationAgent(
        ScriptedDecisionProvider(),
        executor,
        max_tool_calls=1,
    )

    trace = agent.investigate(request())

    assert trace.status == "budget_exhausted"
    assert executor.execute.call_count == 1


def test_duplicate_call_denied():
    provider = Mock()
    executor = Mock()

    provider.decide.return_value = CallDecision(
        action="call_tool",
        tool_call=ToolCall(
            tool_name="get_deployment",
            arguments={
                "namespace": "sentinel-agent",
                "name": "payments",
            },
        ),
    )

    executor.execute.side_effect = successful_result

    agent = InvestigationAgent(
        provider,
        executor,
    )

    trace = agent.investigate(request())

    assert trace.status == "policy_denied"
    assert executor.execute.call_count == 1


def test_cross_namespace_never_executes():
    provider = Mock()
    executor = Mock()

    provider.decide.return_value = CallDecision(
        action="call_tool",
        tool_call=ToolCall(
            tool_name="list_events",
            arguments={
                "namespace": "kube-system",
            },
        ),
    )

    trace = InvestigationAgent(
        provider,
        executor,
    ).investigate(request())

    assert trace.status == "policy_denied"

    executor.execute.assert_not_called()


def test_stop_without_tools():
    provider = Mock()
    executor = Mock()

    provider.decide.return_value = StopDecision(
        action="stop",
        reason="No further evidence required",
    )

    trace = InvestigationAgent(
        provider,
        executor,
    ).investigate(request())

    assert trace.status == "completed"

    executor.execute.assert_not_called()


def test_stop_decision_rejects_tool_call():
    adapter = TypeAdapter(AgentDecision)

    with pytest.raises(ValidationError):
        adapter.validate_python(
            {
                "action": "stop",
                "reason": "Finished",
                "tool_call": {},
            }
        )


def test_existing_evidence_schema_regression():
    from sentinel_ai.models.evidence import (
        IncidentEvidence,
    )

    required = {
        "logs",
        "resources",
        "errors",
    }

    assert required.issubset(IncidentEvidence.model_fields)
