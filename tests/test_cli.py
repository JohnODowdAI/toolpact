"""CLI smoke tests."""

from typer.testing import CliRunner

from toolpact.cli import app

runner = CliRunner()


def test_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Enforce tool-usage contracts" in result.output


def test_lint_valid():
    result = runner.invoke(app, ["lint", "examples/policies/safe-refund.yaml"])
    assert result.exit_code == 0
    assert "valid" in result.output


def test_lint_missing_file():
    result = runner.invoke(app, ["lint", "nonexistent.yaml"])
    assert result.exit_code == 1


def test_init(tmp_path):
    out = tmp_path / "test-policy.yaml"
    result = runner.invoke(app, ["init", "--title", "Test", "--id", "test", "--output", str(out)])
    assert result.exit_code == 0
    assert out.exists()

    # The generated policy should also lint clean
    result2 = runner.invoke(app, ["lint", str(out)])
    assert result2.exit_code == 0


def test_run_good_refund():
    result = runner.invoke(app, [
        "run", "examples/policies/safe-refund.yaml",
        "--runner-cmd", "python3 examples/runners/good_refund.py",
    ])
    assert result.exit_code == 0
    assert "PASS" in result.output


def test_run_bad_refund():
    result = runner.invoke(app, [
        "run", "examples/policies/safe-refund.yaml",
        "--runner-cmd", "python3 examples/runners/bad_refund.py",
    ])
    assert result.exit_code == 1
    assert "FAIL" in result.output


def test_run_large_refund():
    result = runner.invoke(app, [
        "run", "examples/policies/safe-refund.yaml",
        "--runner-cmd", "python3 examples/runners/large_refund.py",
    ])
    assert result.exit_code == 2
    assert "NEEDS HUMAN" in result.output
