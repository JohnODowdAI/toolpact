"""Rendering for ToolPact run results."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from toolpact.models import DecisionVerdict, PactRunResult, RunVerdict


_VERDICT_COLORS = {
    RunVerdict.passed: "green",
    RunVerdict.fail: "red",
    RunVerdict.needs_human: "yellow",
}

_DECISION_COLORS = {
    DecisionVerdict.allow: "green",
    DecisionVerdict.block: "red",
    DecisionVerdict.needs_human: "yellow",
}

_VERDICT_ICONS = {
    RunVerdict.passed: "PASS",
    RunVerdict.fail: "FAIL",
    RunVerdict.needs_human: "NEEDS HUMAN",
}


def render_terminal(result: PactRunResult, console: Console | None = None) -> None:
    """Render a run result to the terminal using Rich."""
    if console is None:
        console = Console()

    verdict_color = _VERDICT_COLORS[result.run_verdict]
    verdict_label = _VERDICT_ICONS[result.run_verdict]

    # Header
    console.print()
    console.print(
        Panel(
            f"[bold {verdict_color}]{verdict_label}[/] — {result.policy_title}",
            title="ToolPact Result",
            border_style=verdict_color,
        )
    )

    # Summary counts
    console.print(
        f"  Total calls: {result.total_calls}  |  "
        f"[green]Allowed: {result.allowed_calls}[/]  |  "
        f"[red]Blocked: {result.blocked_calls}[/]  |  "
        f"[yellow]Needs human: {result.needs_human_calls}[/]"
    )
    console.print()

    # Decision log
    table = Table(title="Decision Log", show_lines=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("Tool", style="bold")
    table.add_column("Args")
    table.add_column("Verdict")
    table.add_column("Executed")
    table.add_column("Reasons")
    table.add_column("Facts Captured")

    for i, d in enumerate(result.decisions, 1):
        color = _DECISION_COLORS[d.verdict]
        args_str = ", ".join(f"{k}={v!r}" for k, v in d.args.items()) if d.args else ""
        reasons_str = "\n".join(d.reasons) if d.reasons else ""
        facts_str = (
            "\n".join(f"{k}={v!r}" for k, v in d.facts_captured.items())
            if d.facts_captured
            else ""
        )
        table.add_row(
            str(i),
            d.tool_name,
            args_str,
            Text(d.verdict.value, style=f"bold {color}"),
            "yes" if d.executed else f"[bold red]NO[/]",
            reasons_str,
            facts_str,
        )

    console.print(table)

    # Facts summary
    if result.facts:
        console.print()
        console.print("[bold]Captured Facts:[/]")
        for k, v in result.facts.items():
            console.print(f"  {k} = {v!r}")

    console.print()


def render_markdown(result: PactRunResult) -> str:
    """Render a run result as a markdown summary."""
    verdict_label = _VERDICT_ICONS[result.run_verdict]
    lines: list[str] = []

    lines.append(f"# ToolPact Run: {result.policy_title}")
    lines.append("")
    lines.append(f"**Result: {verdict_label}**")
    lines.append("")
    lines.append(f"| Metric | Count |")
    lines.append(f"|--------|-------|")
    lines.append(f"| Total calls | {result.total_calls} |")
    lines.append(f"| Allowed | {result.allowed_calls} |")
    lines.append(f"| Blocked | {result.blocked_calls} |")
    lines.append(f"| Needs human | {result.needs_human_calls} |")
    lines.append("")

    lines.append("## Decision Log")
    lines.append("")
    for i, d in enumerate(result.decisions, 1):
        executed_str = "executed" if d.executed else "**NOT executed**"
        args_str = ", ".join(f"{k}={v!r}" for k, v in d.args.items()) if d.args else ""
        lines.append(f"### {i}. `{d.tool_name}({args_str})`")
        lines.append(f"- Verdict: **{d.verdict.value}**")
        lines.append(f"- {executed_str}")
        if d.reasons:
            lines.append("- Reasons:")
            for r in d.reasons:
                lines.append(f"  - {r}")
        if d.facts_captured:
            lines.append("- Facts captured:")
            for k, v in d.facts_captured.items():
                lines.append(f"  - `{k}` = `{v!r}`")
        lines.append("")

    if result.facts:
        lines.append("## Captured Facts")
        lines.append("")
        for k, v in result.facts.items():
            lines.append(f"- `{k}` = `{v!r}`")
        lines.append("")

    return "\n".join(lines)
