"""ToolPact runtime — wraps tool functions with policy enforcement."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from toolpact.errors import HumanApprovalRequiredError, ToolBlockedError
from toolpact.facts import extract_fact
from toolpact.loader import load_policy
from toolpact.models import (
    DecisionVerdict,
    PactRunResult,
    RunVerdict,
    ToolDecision,
    ToolPolicy,
)
from toolpact.rules import evaluate_call


class PactRuntime:
    """Policy-enforced tool runtime.

    Wraps Python callables with pre-call policy checks.
    Blocked or needs_human calls never execute the underlying function.
    """

    def __init__(self, policy: ToolPolicy) -> None:
        self.policy = policy
        self._tools: dict[str, Callable[..., Any]] = {}
        self._decisions: list[ToolDecision] = []
        self._facts: dict[str, Any] = {}
        self._called_tools: list[str] = []
        self._call_counts: dict[str, int] = {"read": 0, "write": 0, "high_risk": 0}
        self._started_at = datetime.now(timezone.utc)

    @classmethod
    def from_file(cls, path: str | Path) -> PactRuntime:
        """Create a runtime from a policy YAML file."""
        policy = load_policy(path)
        return cls(policy)

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        """Register a tool function by name."""
        self._tools[name] = fn

    def tool(self, name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator to register a tool function."""
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.register(name, fn)
            return fn
        return decorator

    def call(self, tool_name: str, **kwargs: Any) -> Any:
        """Attempt a tool call. Enforces policy before execution.

        Returns the tool result if allowed.
        Raises ToolBlockedError if blocked.
        Raises HumanApprovalRequiredError if needs_human.
        """
        verdict, reasons = evaluate_call(
            tool_name=tool_name,
            args=kwargs,
            policy=self.policy,
            facts=self._facts,
            called_tools=self._called_tools,
            call_counts=self._call_counts,
        )

        decision = ToolDecision(
            tool_name=tool_name,
            args=kwargs,
            verdict=verdict,
            reasons=reasons,
        )

        if verdict == DecisionVerdict.block:
            self._decisions.append(decision)
            raise ToolBlockedError(decision)

        if verdict == DecisionVerdict.needs_human:
            self._decisions.append(decision)
            raise HumanApprovalRequiredError(decision)

        # Execute the tool
        fn = self._tools.get(tool_name)
        if fn is None:
            decision.verdict = DecisionVerdict.block
            decision.reasons.append(f"No function registered for tool '{tool_name}'")
            self._decisions.append(decision)
            raise ToolBlockedError(decision)

        result = fn(**kwargs)
        decision.executed = True
        decision.result = result

        # Update tracking
        self._called_tools.append(tool_name)
        tool_def = self.policy.tools.get(tool_name)
        if tool_def:
            self._call_counts[tool_def.risk.value] = (
                self._call_counts.get(tool_def.risk.value, 0) + 1
            )

        # Capture facts
        for fact_def in self.policy.facts:
            if fact_def.from_tool == tool_name:
                val = extract_fact(result, fact_def.path)
                if val is not None:
                    self._facts[fact_def.name] = val
                    decision.facts_captured[fact_def.name] = val

        self._decisions.append(decision)
        return result

    def result(self) -> PactRunResult:
        """Build the run result from accumulated decisions."""
        run = PactRunResult(
            policy_id=self.policy.id,
            policy_title=self.policy.title,
            total_calls=len(self._decisions),
            allowed_calls=sum(
                1 for d in self._decisions if d.verdict == DecisionVerdict.allow
            ),
            blocked_calls=sum(
                1 for d in self._decisions if d.verdict == DecisionVerdict.block
            ),
            needs_human_calls=sum(
                1 for d in self._decisions if d.verdict == DecisionVerdict.needs_human
            ),
            decisions=self._decisions,
            facts=dict(self._facts),
            started_at=self._started_at,
            finished_at=datetime.now(timezone.utc),
        )
        run.run_verdict = run.compute_verdict()
        return run

    def save_result(self, output_dir: str | Path | None = None) -> Path:
        """Save the run result to disk and return the run directory path."""
        run = self.result()
        if output_dir is None:
            ts = run.started_at.strftime("%Y%m%d-%H%M%S")
            output_dir = Path(f".toolpact/runs/{ts}-{self.policy.id}")
        else:
            output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # result.json
        (output_dir / "result.json").write_text(
            run.model_dump_json(indent=2), encoding="utf-8"
        )

        # policy snapshot
        import yaml
        (output_dir / "policy.snapshot.yaml").write_text(
            yaml.dump(self.policy.model_dump(), default_flow_style=False),
            encoding="utf-8",
        )

        # summary.md
        from toolpact.render import render_markdown
        (output_dir / "summary.md").write_text(
            render_markdown(run), encoding="utf-8"
        )

        return output_dir
