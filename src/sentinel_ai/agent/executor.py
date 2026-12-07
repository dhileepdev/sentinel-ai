import json
import logging
import time

from pydantic import ValidationError

from sentinel_ai.agent.errors import (
    AgentError,
    InvalidArgumentsError,
    PolicyDeniedError,
    ToolExecutionError,
    UnknownToolError,
)
from sentinel_ai.agent.policy import ToolPolicy
from sentinel_ai.agent.registry import ToolRegistry
from sentinel_ai.models.agent import (
    ToolCall,
    ToolResult,
)

logger = logging.getLogger(__name__)


class ToolExecutor:
    def __init__(
        self,
        registry: ToolRegistry,
        policy: ToolPolicy,
        max_result_bytes: int = 16_384,
    ) -> None:
        if max_result_bytes <= 0:
            raise ValueError("Result budget must be positive")

        self.registry = registry
        self.policy = policy

        self.max_result_bytes = max_result_bytes

    def execute(
        self,
        call: ToolCall,
    ) -> ToolResult:

        started = time.monotonic()

        def elapsed_ms() -> int:
            return int((time.monotonic() - started) * 1000)

        try:
            spec = self.registry.resolve(call.tool_name)

            try:
                arguments = spec.arguments_model.model_validate(call.arguments)

            except ValidationError as exc:
                raise InvalidArgumentsError("Tool argument validation failed") from exc

            self.policy.authorize(
                spec,
                arguments,
            )

            try:
                observations = spec.handler(arguments)

            except AgentError:
                raise

            except Exception:  # noqa: BLE001
                # Intentional isolation boundary for registered tool handlers.
                logger.error(
                    "Unexpected tool execution failure: tool=%s",
                    call.tool_name,
                )

                return ToolResult(
                    call_id=call.call_id,
                    tool_name=call.tool_name,
                    status="error",
                    error_code="unexpected_tool_error",
                    duration_ms=elapsed_ms(),
                )

            try:
                serialized = json.dumps(
                    observations,
                    allow_nan=False,
                    ensure_ascii=False,
                ).encode("utf-8")

            except (TypeError, ValueError) as exc:
                raise ToolExecutionError(
                    "Tool returned non-serializable observations"
                ) from exc

            if len(serialized) > self.max_result_bytes:
                raise ToolExecutionError("Tool result exceeds byte budget")

            return ToolResult(
                call_id=call.call_id,
                tool_name=call.tool_name,
                status="success",
                observations=observations,
                duration_ms=elapsed_ms(),
            )

        except (
            PolicyDeniedError,
            UnknownToolError,
            InvalidArgumentsError,
        ) as exc:
            return ToolResult(
                call_id=call.call_id,
                tool_name=call.tool_name,
                status="denied",
                error_code=exc.code,
                duration_ms=elapsed_ms(),
            )

        except AgentError as exc:
            return ToolResult(
                call_id=call.call_id,
                tool_name=call.tool_name,
                status="error",
                error_code=exc.code,
                duration_ms=elapsed_ms(),
            )
