"""ToolPact exceptions."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from toolpact.models import ToolDecision


class ToolPactError(Exception):
    """Base exception for ToolPact."""


class PolicyValidationError(ToolPactError):
    """Raised when a policy file is invalid."""


class ToolBlockedError(ToolPactError):
    """Raised when a tool call is blocked by policy."""

    def __init__(self, decision: ToolDecision) -> None:
        self.decision = decision
        reasons = "; ".join(decision.reasons)
        super().__init__(f"Tool '{decision.tool_name}' blocked: {reasons}")


class HumanApprovalRequiredError(ToolPactError):
    """Raised when a tool call requires human approval."""

    def __init__(self, decision: ToolDecision) -> None:
        self.decision = decision
        reasons = "; ".join(decision.reasons)
        super().__init__(
            f"Tool '{decision.tool_name}' requires human approval: {reasons}"
        )
