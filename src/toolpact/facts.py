"""Fact capture from tool results."""

from __future__ import annotations

from typing import Any


def extract_fact(result: Any, path: str) -> Any | None:
    """Extract a value from a tool result using a dotted path.

    Supports dict keys and integer list indices.
    Returns None if the path cannot be resolved.
    """
    current = result
    for segment in path.split("."):
        if isinstance(current, dict):
            if segment in current:
                current = current[segment]
            else:
                return None
        elif isinstance(current, (list, tuple)):
            try:
                current = current[int(segment)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return current
