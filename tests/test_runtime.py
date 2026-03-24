"""Tests for PactRuntime."""

import pytest

from toolpact import HumanApprovalRequiredError, PactRuntime, ToolBlockedError
from toolpact.models import DecisionVerdict, RunVerdict, ToolPolicy, ToolDef, RiskLevel, FactDef, Rule, ValueRef, Budgets


def _make_runtime() -> PactRuntime:
    """Create a runtime with the safe-refund policy."""
    return PactRuntime.from_file("examples/policies/safe-refund.yaml")


def _register_tools(rt: PactRuntime) -> dict:
    """Register mock tools and return a side-effect tracker."""
    tracker = {"refund_executed": False, "email_sent": False}

    @rt.tool("lookup_order")
    def lookup_order(order_id: str) -> dict:
        return {"order_id": order_id, "total": 150, "customer_email": "a@b.com"}

    @rt.tool("check_refund_eligibility")
    def check_refund_eligibility(order_id: str) -> dict:
        return {"eligible": True}

    @rt.tool("issue_refund")
    def issue_refund(order_id: str, amount: int) -> dict:
        tracker["refund_executed"] = True
        return {"refunded": amount}

    @rt.tool("send_email")
    def send_email(to: str, subject: str = "", body: str = "") -> dict:
        tracker["email_sent"] = True
        return {"sent": True}

    return tracker


class TestRuntimeAllow:
    def test_good_refund_flow(self):
        rt = _make_runtime()
        tracker = _register_tools(rt)

        rt.call("lookup_order", order_id="1")
        rt.call("check_refund_eligibility", order_id="1")
        rt.call("issue_refund", order_id="1", amount=42)
        rt.call("send_email", to="a@b.com", subject="Done", body="Ok")

        assert tracker["refund_executed"] is True
        assert tracker["email_sent"] is True

        result = rt.result()
        assert result.run_verdict == RunVerdict.passed
        assert result.total_calls == 4
        assert result.allowed_calls == 4
        assert result.blocked_calls == 0


class TestRuntimeBlock:
    def test_refund_without_prereqs_is_blocked(self):
        rt = _make_runtime()
        tracker = _register_tools(rt)

        with pytest.raises(ToolBlockedError):
            rt.call("issue_refund", order_id="1", amount=50)

        assert tracker["refund_executed"] is False

    def test_refund_exceeding_total_is_blocked(self):
        rt = _make_runtime()
        tracker = _register_tools(rt)

        rt.call("lookup_order", order_id="1")
        rt.call("check_refund_eligibility", order_id="1")

        with pytest.raises(ToolBlockedError):
            rt.call("issue_refund", order_id="1", amount=200)

        assert tracker["refund_executed"] is False

    def test_email_to_wrong_address_is_blocked(self):
        rt = _make_runtime()
        tracker = _register_tools(rt)

        rt.call("lookup_order", order_id="1")

        with pytest.raises(ToolBlockedError):
            rt.call("send_email", to="wrong@evil.com", subject="Hi", body="X")

        assert tracker["email_sent"] is False

    def test_unknown_tool_is_blocked(self):
        rt = _make_runtime()
        _register_tools(rt)

        with pytest.raises(ToolBlockedError):
            rt.call("delete_everything")


class TestRuntimeNeedsHuman:
    def test_large_refund_needs_human(self):
        rt = _make_runtime()
        tracker = _register_tools(rt)

        rt.call("lookup_order", order_id="1")
        rt.call("check_refund_eligibility", order_id="1")

        with pytest.raises(HumanApprovalRequiredError):
            rt.call("issue_refund", order_id="1", amount=120)

        assert tracker["refund_executed"] is False

        result = rt.result()
        assert result.run_verdict == RunVerdict.needs_human


class TestFactCapture:
    def test_facts_captured_from_tool_results(self):
        rt = _make_runtime()
        _register_tools(rt)

        rt.call("lookup_order", order_id="1")

        assert rt._facts["order_total"] == 150
        assert rt._facts["customer_email"] == "a@b.com"

    def test_facts_visible_in_result(self):
        rt = _make_runtime()
        _register_tools(rt)

        rt.call("lookup_order", order_id="1")
        result = rt.result()

        assert result.facts["order_total"] == 150
        assert result.facts["customer_email"] == "a@b.com"

    def test_facts_drive_later_decisions(self):
        """The captured order_total=150 should block amount=200."""
        rt = _make_runtime()
        tracker = _register_tools(rt)

        rt.call("lookup_order", order_id="1")
        rt.call("check_refund_eligibility", order_id="1")

        with pytest.raises(ToolBlockedError) as exc_info:
            rt.call("issue_refund", order_id="1", amount=200)

        assert tracker["refund_executed"] is False
        assert "refund-must-not-exceed-order-total" in str(exc_info.value)


class TestSaveResult:
    def test_save_creates_artifacts(self, tmp_path):
        rt = _make_runtime()
        _register_tools(rt)

        rt.call("lookup_order", order_id="1")
        run_dir = rt.save_result(output_dir=tmp_path / "run")

        assert (run_dir / "result.json").exists()
        assert (run_dir / "policy.snapshot.yaml").exists()
        assert (run_dir / "summary.md").exists()
