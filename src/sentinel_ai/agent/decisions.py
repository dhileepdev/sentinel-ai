from collections.abc import Sequence
from typing import Protocol

from sentinel_ai.models.agent import (
    AgentDecision,
    CallDecision,
    InvestigationRequest,
    StopDecision,
    ToolCall,
    ToolResult,
)


class DecisionProvider(Protocol):
    def decide(
        self,
        request: InvestigationRequest,
        history: Sequence[ToolResult],
    ) -> AgentDecision: ...


class ScriptedDecisionProvider:
    def decide(
        self,
        request: InvestigationRequest,
        history: Sequence[ToolResult],
    ) -> AgentDecision:

        completed_tools = {
            result.tool_name: result for result in history if result.status == "success"
        }

        if "get_deployment" not in completed_tools:
            return CallDecision(
                action="call_tool",
                tool_call=ToolCall(
                    tool_name="get_deployment",
                    arguments={
                        "namespace": request.namespace,
                        "name": request.service_name,
                    },
                ),
            )

        deployment = completed_tools["get_deployment"].observations

        desired = deployment.get(
            "desired_replicas",
            0,
        )

        ready = deployment.get(
            "ready_replicas",
            0,
        )

        if (
            isinstance(desired, int)
            and isinstance(ready, int)
            and ready < desired
            and "list_events" not in completed_tools
        ):
            return CallDecision(
                action="call_tool",
                tool_call=ToolCall(
                    tool_name="list_events",
                    arguments={
                        "namespace": request.namespace,
                        "limit": 20,
                    },
                ),
            )

        if "list_service_endpoints" not in completed_tools:
            return CallDecision(
                action="call_tool",
                tool_call=ToolCall(
                    tool_name="list_service_endpoints",
                    arguments={
                        "namespace": request.namespace,
                        "service_name": (request.service_name),
                    },
                ),
            )

        return StopDecision(
            action="stop",
            reason=("Scripted evidence collection completed"),
        )
