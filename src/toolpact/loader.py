"""Load and validate ToolPact policy files."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from toolpact.errors import PolicyValidationError
from toolpact.models import ToolPolicy


def load_policy(path: str | Path) -> ToolPolicy:
    """Load a ToolPolicy from a YAML file."""
    path = Path(path)
    if not path.exists():
        raise PolicyValidationError(f"Policy file not found: {path}")
    if not path.suffix in (".yaml", ".yml"):
        raise PolicyValidationError(f"Policy file must be .yaml or .yml: {path}")

    try:
        raw = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise PolicyValidationError(f"Invalid YAML: {e}") from e

    if not isinstance(raw, dict):
        raise PolicyValidationError("Policy file must contain a YAML mapping")

    try:
        return ToolPolicy.model_validate(raw)
    except ValidationError as e:
        raise PolicyValidationError(f"Policy validation failed:\n{e}") from e


def lint_policy(path: str | Path) -> list[str]:
    """Lint a policy file and return a list of warnings/errors."""
    issues: list[str] = []
    try:
        policy = load_policy(path)
    except PolicyValidationError as e:
        return [str(e)]

    # Check that rules reference defined tools
    tool_names = set(policy.tools.keys())
    for rule in policy.rules:
        if rule.tool not in tool_names:
            issues.append(
                f"Rule '{rule.name}' references unknown tool '{rule.tool}'"
            )
        if rule.prior_tool and rule.prior_tool not in tool_names:
            issues.append(
                f"Rule '{rule.name}' references unknown prior_tool '{rule.prior_tool}'"
            )

    # Check that facts reference defined tools
    for fact_def in policy.facts:
        if fact_def.from_tool not in tool_names:
            issues.append(
                f"Fact '{fact_def.name}' references unknown tool '{fact_def.from_tool}'"
            )

    # Check that require_fact rules reference defined facts
    fact_names = {f.name for f in policy.facts}
    for rule in policy.rules:
        if rule.type == "require_fact" and rule.fact not in fact_names:
            issues.append(
                f"Rule '{rule.name}' references unknown fact '{rule.fact}'"
            )
        if rule.type == "compare":
            for ref in (rule.left, rule.right):
                if ref and ref.source == "fact" and ref.key not in fact_names:
                    issues.append(
                        f"Rule '{rule.name}' references unknown fact '{ref.key}'"
                    )

    return issues
