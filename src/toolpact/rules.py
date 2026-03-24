"""Deterministic rule engine for ToolPact."""

from __future__ import annotations

from typing import Any

from toolpact.models import (
    Budgets,
    DecisionVerdict,
    Defaults,
    RiskLevel,
    Rule,
    ToolDef,
    ToolPolicy,
)

# Supported comparison operators
_OPS: dict[str, Any] = {
    "eq": lambda a, b: a == b,
    "ne": lambda a, b: a != b,
    "lt": lambda a, b: a < b,
    "lte": lambda a, b: a <= b,
    "gt": lambda a, b: a > b,
    "gte": lambda a, b: a >= b,
}


def _resolve_value_ref(ref, args: dict[str, Any], facts: dict[str, Any]) -> Any | None:
    """Resolve a ValueRef to an actual value."""
    if ref.source == "arg":
        return args.get(ref.key)
    elif ref.source == "fact":
        return facts.get(ref.key)
    elif ref.source == "const":
        return ref.value
    return None


def evaluate_call(
    tool_name: str,
    args: dict[str, Any],
    policy: ToolPolicy,
    facts: dict[str, Any],
    called_tools: list[str],
    call_counts: dict[str, int],
) -> tuple[DecisionVerdict, list[str]]:
    """Evaluate a tool call against the policy.

    Returns (verdict, reasons). All applicable rules are checked;
    the most restrictive verdict wins.
    """
    block_reasons: list[str] = []
    human_reasons: list[str] = []

    # 1. Unknown tool check
    tool_def = policy.tools.get(tool_name)
    if tool_def is None:
        default = policy.defaults.unknown_tools
        if default == "block":
            return DecisionVerdict.block, [f"Unknown tool '{tool_name}' (default: block)"]
        elif default == "needs_human":
            return DecisionVerdict.needs_human, [
                f"Unknown tool '{tool_name}' (default: needs_human)"
            ]
        # allow — continue with no tool_def (treat as read)
        tool_def = ToolDef(risk=RiskLevel.read)

    # 2. Total call budget
    total = sum(call_counts.values())
    if policy.budgets.max_total_calls is not None and total >= policy.budgets.max_total_calls:
        block_reasons.append(
            f"Total call budget exceeded ({total}/{policy.budgets.max_total_calls})"
        )

    # 3. Risk budgets
    risk = tool_def.risk
    if risk in (RiskLevel.write, RiskLevel.high_risk):
        write_count = call_counts.get("write", 0) + call_counts.get("high_risk", 0)
        if risk == RiskLevel.write:
            write_count_for_check = call_counts.get("write", 0)
            if (
                policy.budgets.max_write_calls is not None
                and write_count_for_check >= policy.budgets.max_write_calls
            ):
                block_reasons.append(
                    f"Write call budget exceeded ({write_count_for_check}/{policy.budgets.max_write_calls})"
                )
    if risk == RiskLevel.high_risk:
        hr_count = call_counts.get("high_risk", 0)
        if (
            policy.budgets.max_high_risk_calls is not None
            and hr_count >= policy.budgets.max_high_risk_calls
        ):
            block_reasons.append(
                f"High-risk call budget exceeded ({hr_count}/{policy.budgets.max_high_risk_calls})"
            )

    # 4. Per-rule evaluation
    for rule in policy.rules:
        if rule.tool != tool_name:
            continue

        triggered = False
        reason = ""

        if rule.type == "require_prior_call":
            if rule.prior_tool not in called_tools:
                triggered = True
                reason = f"Rule '{rule.name}': requires prior call to '{rule.prior_tool}'"

        elif rule.type == "require_fact":
            fact_val = facts.get(rule.fact)
            if fact_val is None:
                triggered = True
                reason = f"Rule '{rule.name}': required fact '{rule.fact}' not captured"
            elif rule.op and rule.op in _OPS:
                if not _OPS[rule.op](fact_val, rule.value):
                    triggered = True
                    reason = (
                        f"Rule '{rule.name}': fact '{rule.fact}' = {fact_val!r}, "
                        f"expected {rule.op} {rule.value!r}"
                    )

        elif rule.type == "compare":
            if rule.left and rule.right and rule.op:
                left_val = _resolve_value_ref(rule.left, args, facts)
                right_val = _resolve_value_ref(rule.right, args, facts)
                if left_val is not None and right_val is not None:
                    op_fn = _OPS.get(rule.op)
                    if op_fn and op_fn(left_val, right_val):
                        triggered = True
                        reason = (
                            f"Rule '{rule.name}': {left_val!r} {rule.op} {right_val!r}"
                        )

        if triggered:
            if rule.effect == "block":
                block_reasons.append(reason)
            else:
                human_reasons.append(reason)

    # Determine final verdict
    if block_reasons:
        return DecisionVerdict.block, block_reasons
    if human_reasons:
        return DecisionVerdict.needs_human, human_reasons
    return DecisionVerdict.allow, []
