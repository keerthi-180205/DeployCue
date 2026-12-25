"""Small types shared by the agent loop and the model clients."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class TextBlock:
    text: str


@dataclass
class ToolUseBlock:
    """The model's proposal: 'I want to call this tool with these inputs.'"""

    id: str
    name: str
    input: dict[str, Any]


Block = TextBlock | ToolUseBlock


@dataclass
class ModelResponse:
    content: list[Block]
    stop_reason: str  # "end_turn", "tool_use", "max_tokens", ...


class ModelClient(Protocol):
    """Anything that can answer one model turn. Real: Anthropic. Tests: a scripted fake."""

    def create(
        self, *, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> ModelResponse: ...


@dataclass
class RunResult:
    final_text: str
    stop_reason: str  # "completed", "max_steps", or the model's own stop reason
    steps: int
    messages: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)  # the audit trail
