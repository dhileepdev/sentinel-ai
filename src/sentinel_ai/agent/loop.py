import json

from sentinel_ai.agent.decisions import DecisionProvider
from sentinel_ai.agent.errors import DecisionError
from sentinel_ai.agent.executor import ToolExecutor
from sentinel_ai.models.agent import (
    CallDecision,
    InvestigationRequest,
    InvestigationTrace,
    StopDecision,
    ToolResult,
)


class InvestigationAgent:
    def __init__(
        self,
        provider: DecisionProvider,
        executor: ToolExecutor,
        max_tool_calls: int = 5,
    ) -> None:
        if not 1 <= max_tool_calls <= 20:
            raise ValueError("Tool budget must be between 1 and 20")

        self.provider = provider
        self.executor = executor
        self.max_tool_calls = max_tool_calls

    def investigate(
        self,
        request: InvestigationRequest,
    ) -> InvestigationTrace:

        history: list[ToolResult] = []
        seen_calls: set[str] = set()

        def finish(
            status,
            reason: str,
        ) -> InvestigationTrace:

            return InvestigationTrace(
                investigation_id=(request.investigation_id),
                status=status,
                tool_results=history,
                termination_reason=reason,
            )

        # One additional decision permits a stop
        # after the last authorized tool call.
        for _ in range(self.max_tool_calls + 1):
            try:
                decision = self.provider.decide(
                    request,
                    tuple(history),
                )

            except DecisionError:
                return finish(
                    "decision_failed",
                    "Decision provider failed",
                )

            if isinstance(
                decision,
                StopDecision,
            ):
                return finish(
                    "completed",
                    decision.reason,
                )

            if not isinstance(
                decision,
                CallDecision,
            ):
                return finish(
                    "decision_failed",
                    "Unsupported decision type",
                )

            if len(history) >= self.max_tool_calls:
                return finish(
                    "budget_exhausted",
                    "Maximum tool calls reached",
                )

            call = decision.tool_call

            # Bind each request to this investigation.
            if call.arguments.get("namespace") != request.namespace:
                return finish(
                    "policy_denied",
                    "Cross-namespace request denied",
                )

            fingerprint = json.dumps(
                {
                    "tool": call.tool_name,
                    "arguments": call.arguments,
                },
                sort_keys=True,
                separators=(",", ":"),
            )

            if fingerprint in seen_calls:
                return finish(
                    "policy_denied",
                    "Repeated tool call denied",
                )

            seen_calls.add(fingerprint)

            result = self.executor.execute(call)

            history.append(result)

            if result.status == "denied":
                return finish(
                    "policy_denied",
                    result.error_code or "Tool request denied",
                )

            if result.status == "error":
                return finish(
                    "tool_failed",
                    result.error_code or "Tool execution failed",
                )

        return finish(
            "budget_exhausted",
            "Investigation budget exhausted",
        )
