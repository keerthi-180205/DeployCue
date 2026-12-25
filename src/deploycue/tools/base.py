"""The tool interface: what a tool is, what it returns, and how it is described to the model."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from enum import IntEnum
from typing import Any, ClassVar

from pydantic import BaseModel, Field, ValidationError


class Tier(IntEnum):
    """Risk tier of a tool. The policy engine decides what to do based on this."""

    READ_ONLY = 1  # looks, changes nothing
    REVERSIBLE = 2  # cheap to undo, logged
    COSTLY = 3  # spends money or opens access: needs approval
    DESTRUCTIVE = 4  # deletes things: needs approval with a clear summary


class ToolResult(BaseModel):
    """What every tool returns. The model reads this, so it must be structured and small."""

    ok: bool
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None

    def to_text(self) -> str:
        return json.dumps(self.model_dump(exclude_none=True), default=str)


class Tool(ABC):
    """Base class for every tool.

    A tool has a name, a description (the model reads it to decide when to use the tool),
    a tier, and a pydantic model describing its inputs.
    """

    name: ClassVar[str]
    description: ClassVar[str]
    tier: ClassVar[Tier]
    input_model: ClassVar[type[BaseModel]]

    @abstractmethod
    def run(self, params: Any) -> ToolResult:
        """Do the work. `params` is an already-validated instance of `input_model`."""

    def schema(self) -> dict[str, Any]:
        """The tool definition sent to the model (Anthropic tool-use format)."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_model.model_json_schema(),
        }

    def execute(self, raw_input: dict[str, Any]) -> ToolResult:
        """Validate what the model sent, then run. Never raises: errors become results.

        The model can send anything, so input is always validated before use.
        """
        try:
            params = self.input_model.model_validate(raw_input)
        except ValidationError as exc:
            return ToolResult(ok=False, error=f"invalid input: {_short_errors(exc)}")
        try:
            return self.run(params)
        except Exception as exc:  # a tool bug must not crash the whole agent run
            return ToolResult(ok=False, error=f"tool crashed: {type(exc).__name__}")


def _short_errors(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        where = ".".join(str(p) for p in err["loc"]) or "input"
        parts.append(f"{where}: {err['msg']}")
    return "; ".join(parts)
