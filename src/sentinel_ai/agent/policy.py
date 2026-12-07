from dataclasses import dataclass

from pydantic import BaseModel

from sentinel_ai.agent.errors import PolicyDeniedError
from sentinel_ai.agent.registry import ToolSpec


@dataclass(frozen=True, slots=True)
class ToolPolicy:
    allowed_namespaces: frozenset[str]
    allowed_tools: frozenset[str]

    def authorize(
        self,
        spec: ToolSpec,
        arguments: BaseModel,
    ) -> None:

        if not spec.read_only:
            raise PolicyDeniedError("Mutating tools are prohibited")

        if spec.name not in self.allowed_tools:
            raise PolicyDeniedError("Tool is not authorized")

        namespace = getattr(
            arguments,
            "namespace",
            None,
        )

        if namespace not in self.allowed_namespaces:
            raise PolicyDeniedError("Namespace is not authorized")
