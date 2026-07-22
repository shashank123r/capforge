"""Custom exceptions for the CapForge MCP adapter."""

from __future__ import annotations

from typing import Any

from capforge import PolicyDecision


class MCPPermissionError(PermissionError):
    """Raised when an MCP tool invocation is denied by ACM authorization.

    Attributes
    ----------
    tool_name:
        The name of the tool that was denied.
    decision:
        The structured ``PolicyDecision`` from the ACM runtime evaluator.
    message:
        Human-readable error message combining the tool name and reason.
    """

    def __init__(
        self,
        *,
        result: PolicyDecision,
        tool_name: str,
    ) -> None:
        msg = (
            f"ACM denied tool '{tool_name}': {result.reason} "
            f"(constraint: {result.failed_constraint})"
        )
        self.tool_name: str = tool_name
        self.decision: PolicyDecision = result
        super().__init__(msg)

    @property
    def to_mcp_error(self) -> dict[str, Any]:
        """Return a structured error dict suitable for MCP error responses."""
        return {
            "code": -32000,
            "message": str(self),
            "data": {
                "tool": self.tool_name,
                "constraint": self.decision.failed_constraint,
                "reason": self.decision.reason,
                "allowed": self.decision.allowed,
                "remaining_budget": self.decision.remaining_budget,
            },
        }
