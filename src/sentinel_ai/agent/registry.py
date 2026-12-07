from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, JsonValue

from sentinel_ai.agent.errors import UnknownToolError


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    arguments_model: type[BaseModel]

    handler: Callable[
        [BaseModel],
        dict[str, JsonValue],
    ]

    read_only: bool = True


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"Duplicate tool: {spec.name}")

        self._tools[spec.name] = spec

    def resolve(self, name: str) -> ToolSpec:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise UnknownToolError("Tool is not registered") from exc

    def schemas(
        self,
    ) -> list[dict[str, JsonValue]]:
        return [
            {
                "name": spec.name,
                "description": spec.description,
                "arguments": (spec.arguments_model.model_json_schema()),
            }
            for spec in self._tools.values()
            if spec.read_only
        ]
