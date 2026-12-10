from sentinel_ai.agent.decisions import (
    DecisionProvider,
)
from sentinel_ai.agent.errors import DecisionError
from sentinel_ai.agent.executor import ToolExecutor
from sentinel_ai.memory.errors import InvalidTransition
from sentinel_ai.memory.repository import (
    InvestigationRepository,
)
from sentinel_ai.models.agent import (
    CallDecision,
    InvestigationRequest,
    StopDecision,
)
from sentinel_ai.models.memory import (
    InvestigationState,
    StoredObservation,
    call_fingerprint,
)


class PersistentInvestigationAgent:
    def __init__(
        self,
        provider: DecisionProvider,
        executor: ToolExecutor,
        repository: InvestigationRepository,
    ):
        self.provider = provider
        self.executor = executor
        self.repository = repository

    def start(
        self,
        request: InvestigationRequest,
        *,
        max_tool_calls: int = 5,
    ) -> InvestigationState:

        state = InvestigationState(
            request=request,
            max_tool_calls=max_tool_calls,
        )

        return self.repository.create(state)

    def _checkpoint(
        self,
        state: InvestigationState,
        **changes,
    ) -> InvestigationState:

        updated = InvestigationState.model_validate(
            {
                **state.model_dump(),
                **changes,
            }
        )

        return self.repository.save(
            updated,
            expected_revision=state.revision,
        )

    def _finish(
        self,
        state: InvestigationState,
        status: str,
        reason: str,
    ) -> InvestigationState:

        return self._checkpoint(
            state,
            status=status,
            termination_reason=reason,
            pending_call=None,
        )

    def run(
        self,
        investigation_id: str,
        *,
        pause_after: int | None = None,
        allow_recovery: bool = False,
    ) -> InvestigationState:

        if pause_after is not None and pause_after < 1:
            raise ValueError("Pause budget must be positive")

        state = self.repository.load(investigation_id)

        if state.terminal:
            raise InvalidTransition("Terminal investigation cannot resume")

        if state.status == "running" and not allow_recovery:
            raise InvalidTransition("Recovery requires explicit authorization")

        state = self._checkpoint(
            state,
            status="running",
            termination_reason=None,
        )

        executed_this_run = 0

        while True:
            if pause_after is not None and executed_this_run >= pause_after:
                return self._checkpoint(
                    state,
                    status="paused",
                    termination_reason=("Operator checkpoint requested"),
                )

            if state.pending_call is None:
                history = tuple(item.result for item in state.observations)

                try:
                    decision = self.provider.decide(
                        state.request,
                        history,
                    )

                except DecisionError:
                    return self._finish(
                        state,
                        "failed",
                        "Decision provider failed",
                    )

                if isinstance(decision, StopDecision):
                    return self._finish(
                        state,
                        "completed",
                        decision.reason,
                    )

                if not isinstance(
                    decision,
                    CallDecision,
                ):
                    return self._finish(
                        state,
                        "failed",
                        "Unsupported decision",
                    )

                if state.remaining_calls <= 0:
                    return self._finish(
                        state,
                        "budget_exhausted",
                        "Tool-call budget exhausted",
                    )

                call = decision.tool_call

                if call.arguments.get("namespace") != state.request.namespace:
                    return self._finish(
                        state,
                        "denied",
                        "Cross-namespace call denied",
                    )

                fingerprint = call_fingerprint(call)

                seen = {item.fingerprint for item in state.observations}

                if fingerprint in seen:
                    return self._finish(
                        state,
                        "denied",
                        "Repeated tool call denied",
                    )

                state = self._checkpoint(
                    state,
                    pending_call=call,
                )

            call = state.pending_call

            if call is None:
                raise RuntimeError("Missing pending tool call")

            # Recheck namespace binding when replaying
            # a persisted pending call.
            if call.arguments.get("namespace") != state.request.namespace:
                return self._finish(
                    state,
                    "denied",
                    "Invalid pending namespace",
                )

            result = self.executor.execute(call)

            if result.call_id != call.call_id or result.tool_name != call.tool_name:
                return self._finish(
                    state,
                    "failed",
                    "Tool result identity mismatch",
                )

            observation = StoredObservation(
                fingerprint=call_fingerprint(call),
                result=result,
            )

            observations = [
                *state.observations,
                observation,
            ]

            changes = {
                "observations": observations,
                "pending_call": None,
            }

            if result.status == "denied":
                changes.update(
                    {
                        "status": "denied",
                        "termination_reason": (
                            result.error_code or "Tool authorization denied"
                        ),
                    }
                )

            elif result.status == "error":
                changes.update(
                    {
                        "status": "failed",
                        "termination_reason": (
                            result.error_code or "Tool execution failed"
                        ),
                    }
                )

            state = self._checkpoint(
                state,
                **changes,
            )

            executed_this_run += 1

            if state.terminal:
                return state
