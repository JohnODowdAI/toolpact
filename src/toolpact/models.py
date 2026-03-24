"""ToolPact domain models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


# --- Policy models ---


class RiskLevel(str, Enum):
    read = "read"
    write = "write"
    high_risk = "high_risk"


class ToolDef(BaseModel):
    risk: RiskLevel = RiskLevel.read


class FactDef(BaseModel):
    name: str
    from_tool: str
    path: str


class Budgets(BaseModel):
    max_total_calls: int | None = None
    max_write_calls: int | None = None
    max_high_risk_calls: int | None = None


class Defaults(BaseModel):
    unknown_tools: Literal["allow", "block", "needs_human"] = "block"


class ValueRef(BaseModel):
    source: Literal["arg", "fact", "const"]
    key: str | None = None
    value: Any | None = None


class Rule(BaseModel):
    name: str
    type: Literal["require_prior_call", "require_fact", "compare"]
    tool: str
    effect: Literal["block", "needs_human"] = "block"

    # require_prior_call
    prior_tool: str | None = None

    # require_fact
    fact: str | None = None
    op: str | None = None
    value: Any | None = None

    # compare
    left: ValueRef | None = None
    right: ValueRef | None = None


class ToolPolicy(BaseModel):
    version: str = "0.1"
    id: str
    title: str
    description: str | None = None
    defaults: Defaults = Field(default_factory=Defaults)
    tools: dict[str, ToolDef] = Field(default_factory=dict)
    facts: list[FactDef] = Field(default_factory=list)
    budgets: Budgets = Field(default_factory=Budgets)
    rules: list[Rule] = Field(default_factory=list)


# --- Runtime models ---


class DecisionVerdict(str, Enum):
    allow = "allow"
    block = "block"
    needs_human = "needs_human"


class ToolDecision(BaseModel):
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    verdict: DecisionVerdict
    reasons: list[str] = Field(default_factory=list)
    executed: bool = False
    result: Any | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    facts_captured: dict[str, Any] = Field(default_factory=dict)


class RunVerdict(str, Enum):
    passed = "pass"
    fail = "fail"
    needs_human = "needs_human"


class PactRunResult(BaseModel):
    policy_id: str
    policy_title: str
    run_verdict: RunVerdict = RunVerdict.passed
    total_calls: int = 0
    allowed_calls: int = 0
    blocked_calls: int = 0
    needs_human_calls: int = 0
    decisions: list[ToolDecision] = Field(default_factory=list)
    facts: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None

    def compute_verdict(self) -> RunVerdict:
        if self.blocked_calls > 0:
            return RunVerdict.fail
        if self.needs_human_calls > 0:
            return RunVerdict.needs_human
        return RunVerdict.passed
