"""Adapter from the Anthropic SDK to our small ModelClient interface."""

from __future__ import annotations

from typing import Any

from deploycue.agent.types import Block, ModelResponse, TextBlock, ToolUseBlock

DEFAULT_MODEL = "claude-sonnet-5-5"


class AnthropicModelClient:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        max_tokens: int = 4096,
        client: Any | None = None,
    ) -> None:
        if client is None:
            import anthropic  # imported here so tests and tools do not need an API key

            client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        self._client = client
        self._model = model
        self._max_tokens = max_tokens

    def create(
        self, *, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> ModelResponse:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            system=system,
            messages=messages,
            tools=tools,
        )
        content: list[Block] = []
        for block in response.content:
            if block.type == "text":
                content.append(TextBlock(block.text))
            elif block.type == "tool_use":
                content.append(ToolUseBlock(block.id, block.name, dict(block.input)))
        return ModelResponse(content=content, stop_reason=response.stop_reason)
