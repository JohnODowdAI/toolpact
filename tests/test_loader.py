"""Tests for policy loading and linting."""

import tempfile
from pathlib import Path

import pytest
import yaml

from toolpact.errors import PolicyValidationError
from toolpact.loader import lint_policy, load_policy


def _write_policy(tmp_path: Path, data: dict) -> Path:
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(data))
    return p


def test_load_valid_policy(tmp_path):
    data = {
        "version": "0.1",
        "id": "test",
        "title": "Test Policy",
        "defaults": {"unknown_tools": "block"},
        "tools": {"read_thing": {"risk": "read"}},
        "facts": [],
        "budgets": {},
        "rules": [],
    }
    p = _write_policy(tmp_path, data)
    policy = load_policy(p)
    assert policy.id == "test"
    assert policy.title == "Test Policy"


def test_load_missing_file():
    with pytest.raises(PolicyValidationError, match="not found"):
        load_policy("/nonexistent/policy.yaml")


def test_load_invalid_yaml(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("{{invalid")
    with pytest.raises(PolicyValidationError):
        load_policy(p)


def test_load_missing_required_fields(tmp_path):
    p = _write_policy(tmp_path, {"version": "0.1"})
    with pytest.raises(PolicyValidationError, match="validation failed"):
        load_policy(p)


def test_lint_valid_policy():
    issues = lint_policy("examples/policies/safe-refund.yaml")
    assert issues == []


def test_lint_unknown_tool_in_rule(tmp_path):
    data = {
        "version": "0.1",
        "id": "test",
        "title": "Test",
        "tools": {"a": {"risk": "read"}},
        "rules": [
            {
                "name": "r1",
                "type": "require_prior_call",
                "tool": "nonexistent",
                "prior_tool": "a",
                "effect": "block",
            }
        ],
    }
    p = _write_policy(tmp_path, data)
    issues = lint_policy(p)
    assert any("nonexistent" in i for i in issues)
