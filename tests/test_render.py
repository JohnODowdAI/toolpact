"""Tests for rendering."""

from toolpact.models import DecisionVerdict, PactRunResult, RunVerdict, ToolDecision
from toolpact.render import render_markdown, render_terminal


def _make_result() -> PactRunResult:
    return PactRunResult(
        policy_id="test",
        policy_title="Test Policy",
        run_verdict=RunVerdict.fail,
        total_calls=2,
        allowed_calls=1,
        blocked_calls=1,
        decisions=[
            ToolDecision(
                tool_name="lookup",
                args={"id": "1"},
                verdict=DecisionVerdict.allow,
                executed=True,
                facts_captured={"total": 100},
            ),
            ToolDecision(
                tool_name="refund",
                args={"amount": 200},
                verdict=DecisionVerdict.block,
                reasons=["amount exceeds total"],
            ),
        ],
        facts={"total": 100},
    )


def test_render_markdown_contains_key_info():
    md = render_markdown(_make_result())
    assert "FAIL" in md
    assert "Test Policy" in md
    assert "refund" in md
    assert "amount exceeds total" in md
    assert "NOT executed" in md
    assert "total" in md


def test_render_terminal_does_not_crash():
    from rich.console import Console
    from io import StringIO

    buf = StringIO()
    console = Console(file=buf, force_terminal=True)
    render_terminal(_make_result(), console)
    output = buf.getvalue()
    assert "FAIL" in output
    assert "refund" in output
