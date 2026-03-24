"""Tests for ToolPact models."""

from toolpact.models import (
    Budgets,
    Defaults,
    PactRunResult,
    RunVerdict,
    ToolPolicy,
)


def test_policy_defaults():
    policy = ToolPolicy(id="test", title="Test")
    assert policy.defaults.unknown_tools == "block"
    assert policy.budgets.max_total_calls is None
    assert policy.tools == {}
    assert policy.rules == []


def test_run_verdict_computation():
    run = PactRunResult(policy_id="t", policy_title="T")
    assert run.compute_verdict() == RunVerdict.passed

    run.blocked_calls = 1
    assert run.compute_verdict() == RunVerdict.fail

    run.blocked_calls = 0
    run.needs_human_calls = 1
    assert run.compute_verdict() == RunVerdict.needs_human
