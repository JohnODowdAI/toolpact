"""ToolPact CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer(
    name="toolpact",
    help="Enforce tool-usage contracts on agent tool calls.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def init(
    title: str = typer.Option(..., help="Policy title"),
    id: str = typer.Option(..., help="Policy identifier"),
    output: Path = typer.Option(Path("policy.yaml"), help="Output file path"),
) -> None:
    """Scaffold a starter policy YAML file."""
    import yaml

    template = {
        "version": "0.1",
        "id": id,
        "title": title,
        "defaults": {"unknown_tools": "block"},
        "tools": {
            "example_read": {"risk": "read"},
            "example_write": {"risk": "write"},
        },
        "facts": [
            {"name": "example_value", "from_tool": "example_read", "path": "value"},
        ],
        "budgets": {
            "max_total_calls": 10,
            "max_write_calls": 3,
            "max_high_risk_calls": 1,
        },
        "rules": [
            {
                "name": "write-requires-read",
                "type": "require_prior_call",
                "tool": "example_write",
                "prior_tool": "example_read",
                "effect": "block",
            },
        ],
    }

    output.write_text(yaml.dump(template, default_flow_style=False, sort_keys=False))
    console.print(f"[green]Created policy:[/] {output}")


@app.command()
def lint(
    policy_path: Path = typer.Argument(..., help="Path to policy YAML"),
) -> None:
    """Validate a policy file and report issues."""
    from toolpact.loader import lint_policy

    issues = lint_policy(policy_path)
    if not issues:
        console.print(f"[green]Policy is valid:[/] {policy_path}")
    else:
        console.print(f"[red]Policy issues found:[/] {policy_path}")
        for issue in issues:
            console.print(f"  - {issue}")
        raise typer.Exit(code=1)


@app.command()
def run(
    policy_path: Path = typer.Argument(..., help="Path to policy YAML"),
    runner_cmd: str = typer.Option(..., help="Runner command to execute"),
    output_dir: Path | None = typer.Option(None, help="Output directory for run artifacts"),
) -> None:
    """Run a tool policy against a runner subprocess."""
    import os

    from toolpact.loader import load_policy
    from toolpact.models import PactRunResult
    from toolpact.render import render_terminal

    # Validate policy first
    policy = load_policy(policy_path)

    # Prepare run directory
    from datetime import datetime, timezone

    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    if output_dir is None:
        run_dir = Path(f".toolpact/runs/{ts}-{policy.id}")
    else:
        run_dir = output_dir
    run_dir.mkdir(parents=True, exist_ok=True)

    # Set environment variables for the runner
    env = os.environ.copy()
    env["TOOLPACT_POLICY_PATH"] = str(policy_path.resolve())
    env["TOOLPACT_RUN_DIR"] = str(run_dir.resolve())

    # Run the subprocess
    console.print(f"[bold]Running:[/] {runner_cmd}")
    console.print(f"[bold]Policy:[/] {policy_path}")
    console.print()

    proc = subprocess.run(
        runner_cmd,
        shell=True,
        capture_output=True,
        text=True,
        env=env,
    )

    # Save stdout/stderr
    (run_dir / "stdout.log").write_text(proc.stdout, encoding="utf-8")
    (run_dir / "stderr.log").write_text(proc.stderr, encoding="utf-8")

    # Load result.json produced by the runner
    result_path = run_dir / "result.json"
    if not result_path.exists():
        console.print("[red]Runner did not produce result.json[/]")
        if proc.stdout:
            console.print("[dim]stdout:[/]")
            console.print(proc.stdout)
        if proc.stderr:
            console.print("[dim]stderr:[/]")
            console.print(proc.stderr)
        raise typer.Exit(code=1)

    result = PactRunResult.model_validate_json(result_path.read_text())
    render_terminal(result, console)

    # Save summary
    from toolpact.render import render_markdown

    (run_dir / "summary.md").write_text(render_markdown(result), encoding="utf-8")

    console.print(f"[dim]Run artifacts saved to: {run_dir}[/]")

    # Exit with appropriate code
    if result.run_verdict.value == "fail":
        raise typer.Exit(code=1)
    elif result.run_verdict.value == "needs_human":
        raise typer.Exit(code=2)


@app.command()
def render(
    result_path: Path = typer.Argument(..., help="Path to result.json"),
) -> None:
    """Render a result.json as terminal output."""
    from toolpact.models import PactRunResult
    from toolpact.render import render_terminal

    if not result_path.exists():
        console.print(f"[red]File not found:[/] {result_path}")
        raise typer.Exit(code=1)

    result = PactRunResult.model_validate_json(result_path.read_text())
    render_terminal(result, console)
