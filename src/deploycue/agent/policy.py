"""The policy: the code that decides whether a proposed tool call may run.

Phase 1 has only a minimal policy. Phase 2 replaces it with the full engine
(approvals, limits, budgets). The place it is called from does not change.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from deploycue.tools.base import Tier, Tool


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


class Policy(Protocol):
    def decide(self, tool: Tool, raw_input: dict[str, Any]) -> Decision: ...


class MaxTierPolicy:
    """Allow tools up to a maximum tier and deny everything above it."""

    def __init__(self, max_tier: Tier = Tier.READ_ONLY) -> None:
        self._max_tier = max_tier

    def decide(self, tool: Tool, raw_input: dict[str, Any]) -> Decision:
        if tool.tier <= self._max_tier:
            return Decision(True, f"tier {int(tool.tier)} is within the allowed maximum")
        return Decision(
            False,
            f"tier {int(tool.tier)} tools need approval; maximum allowed is {int(self._max_tier)}",
        )
