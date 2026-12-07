class AgentError(Exception):
    code = "agent_error"


class UnknownToolError(AgentError):
    code = "unknown_tool"


class PolicyDeniedError(AgentError):
    code = "policy_denied"


class InvalidArgumentsError(AgentError):
    code = "invalid_arguments"


class ToolExecutionError(AgentError):
    code = "tool_execution_failed"


class DecisionError(AgentError):
    code = "decision_failed"
