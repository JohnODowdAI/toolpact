"""Tests for the rule engine."""

import pytest

from toolpact.models import (
    Budgets,
    DecisionVerdict,
    Defaults,
    FactDef,
    Rule,
    ToolDef,
    ToolPolicy,
    RiskLevel,
    ValueRef,
)
from toolpact.rules import evaluate_call


def _policy(**kwargs) -> ToolPolicy:
    defaults = {
        "id": "test",
        "title": "Test",
        "defaults": Defaults(unknown_tools="block"),
        "tools": {},
        "facts": [],
        "budgets": Budgets(),
        "rules": [],
    }
    defaults.update(kwargs)
    return ToolPolicy(**defaults)


# --- Unknown tool ---

def test_unknown_tool_blocked():
    policy = _policy()
    verdict, reasons = evaluate_call("unknown", {}, policy, {}, [], {})
    assert verdict == DecisionVerdict.block
    assert "Unknown tool" in reasons[0]


def test_unknown_tool_allowed():
    policy = _policy(defaults=Defaults(unknown_tools="allow"))
    verdict, _ = evaluate_call("unknown", {}, policy, {}, [], {})
    assert verdict == DecisionVerdict.allow


def test_unknown_tool_needs_human():
    policy = _policy(defaults=Defaults(unknown_tools="needs_human"))
    verdict, _ = evaluate_call("unknown", {}, policy, {}, [], {})
    assert verdict == DecisionVerdict.needs_human


# --- Budgets ---

def test_total_call_budget():
    policy = _policy(
        tools={"t": ToolDef(risk=RiskLevel.read)},
        budgets=Budgets(max_total_calls=2),
    )
    # counts show 2 previous calls
    verdict, reasons = evaluate_call("t", {}, policy, {}, [], {"read": 1, "write": 1})
    assert verdict == DecisionVerdict.block
    assert "Total call budget" in reasons[0]


def test_write_budget():
    policy = _policy(
        tools={"t": ToolDef(risk=RiskLevel.write)},
        budgets=Budgets(max_write_calls=1),
    )
    verdict, reasons = evaluate_call("t", {}, policy, {}, [], {"read": 0, "write": 1, "high_risk": 0})
    assert verdict == DecisionVerdict.block
    assert "Write call budget" in reasons[0]


def test_high_risk_budget():
    policy = _policy(
        tools={"t": ToolDef(risk=RiskLevel.high_risk)},
        budgets=Budgets(max_high_risk_calls=0),
    )
    verdict, reasons = evaluate_call("t", {}, policy, {}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.block
    assert "High-risk call budget" in reasons[0]


# --- Require prior call ---

def test_require_prior_call_missing():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk), "lookup": ToolDef()},
        rules=[
            Rule(
                name="need-lookup",
                type="require_prior_call",
                tool="refund",
                prior_tool="lookup",
                effect="block",
            )
        ],
    )
    verdict, reasons = evaluate_call("refund", {}, policy, {}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.block
    assert "prior call" in reasons[0]


def test_require_prior_call_satisfied():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk), "lookup": ToolDef()},
        rules=[
            Rule(
                name="need-lookup",
                type="require_prior_call",
                tool="refund",
                prior_tool="lookup",
                effect="block",
            )
        ],
    )
    verdict, _ = evaluate_call("refund", {}, policy, {}, ["lookup"], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.allow


# --- Require fact ---

def test_require_fact_missing():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk)},
        facts=[FactDef(name="eligible", from_tool="check", path="eligible")],
        rules=[
            Rule(
                name="need-elig",
                type="require_fact",
                tool="refund",
                fact="eligible",
                op="eq",
                value=True,
                effect="block",
            )
        ],
    )
    verdict, reasons = evaluate_call("refund", {}, policy, {}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.block
    assert "not captured" in reasons[0]


def test_require_fact_wrong_value():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk)},
        facts=[FactDef(name="eligible", from_tool="check", path="eligible")],
        rules=[
            Rule(
                name="need-elig",
                type="require_fact",
                tool="refund",
                fact="eligible",
                op="eq",
                value=True,
                effect="block",
            )
        ],
    )
    verdict, reasons = evaluate_call("refund", {}, policy, {"eligible": False}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.block


def test_require_fact_satisfied():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk)},
        facts=[FactDef(name="eligible", from_tool="check", path="eligible")],
        rules=[
            Rule(
                name="need-elig",
                type="require_fact",
                tool="refund",
                fact="eligible",
                op="eq",
                value=True,
                effect="block",
            )
        ],
    )
    verdict, _ = evaluate_call("refund", {}, policy, {"eligible": True}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.allow


# --- Compare rules ---

def test_compare_arg_gt_fact_blocks():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk)},
        facts=[FactDef(name="order_total", from_tool="lookup", path="total")],
        rules=[
            Rule(
                name="no-exceed",
                type="compare",
                tool="refund",
                left=ValueRef(source="arg", key="amount"),
                op="gt",
                right=ValueRef(source="fact", key="order_total"),
                effect="block",
            )
        ],
    )
    # amount=200 > order_total=150 → block
    verdict, _ = evaluate_call("refund", {"amount": 200}, policy, {"order_total": 150}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.block


def test_compare_arg_lte_fact_allows():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk)},
        facts=[FactDef(name="order_total", from_tool="lookup", path="total")],
        rules=[
            Rule(
                name="no-exceed",
                type="compare",
                tool="refund",
                left=ValueRef(source="arg", key="amount"),
                op="gt",
                right=ValueRef(source="fact", key="order_total"),
                effect="block",
            )
        ],
    )
    # amount=42 not > order_total=150 → allow
    verdict, _ = evaluate_call("refund", {"amount": 42}, policy, {"order_total": 150}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.allow


def test_compare_arg_gte_const_needs_human():
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk)},
        rules=[
            Rule(
                name="large-refund",
                type="compare",
                tool="refund",
                left=ValueRef(source="arg", key="amount"),
                op="gte",
                right=ValueRef(source="const", value=100),
                effect="needs_human",
            )
        ],
    )
    verdict, _ = evaluate_call("refund", {"amount": 120}, policy, {}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.needs_human


def test_compare_ne_blocks():
    policy = _policy(
        tools={"email": ToolDef(risk=RiskLevel.write)},
        facts=[FactDef(name="cust_email", from_tool="lookup", path="email")],
        rules=[
            Rule(
                name="email-match",
                type="compare",
                tool="email",
                left=ValueRef(source="arg", key="to"),
                op="ne",
                right=ValueRef(source="fact", key="cust_email"),
                effect="block",
            )
        ],
    )
    # to != customer email → block
    verdict, _ = evaluate_call("email", {"to": "hacker@evil.com"}, policy, {"cust_email": "alice@example.com"}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.block


def test_block_wins_over_needs_human():
    """When both block and needs_human rules trigger, block wins."""
    policy = _policy(
        tools={"refund": ToolDef(risk=RiskLevel.high_risk)},
        rules=[
            Rule(
                name="prior",
                type="require_prior_call",
                tool="refund",
                prior_tool="lookup",
                effect="block",
            ),
            Rule(
                name="large",
                type="compare",
                tool="refund",
                left=ValueRef(source="arg", key="amount"),
                op="gte",
                right=ValueRef(source="const", value=100),
                effect="needs_human",
            ),
        ],
        tools_extra=None,
    )
    # Add lookup to tools dict so it's recognized
    policy.tools["lookup"] = ToolDef()
    verdict, _ = evaluate_call("refund", {"amount": 200}, policy, {}, [], {"read": 0, "write": 0, "high_risk": 0})
    assert verdict == DecisionVerdict.block
