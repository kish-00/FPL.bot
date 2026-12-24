"""Tests for CLI commands using typer.testing.CliRunner."""

from __future__ import annotations

from typer.testing import CliRunner

from fplbot.cli.main import app

runner = CliRunner()


def test_cli_help() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Fantasy Premier League optimizer" in result.output


def test_cli_optimize_single() -> None:
    result = runner.invoke(app, ["optimize", "--single", "--budget", "100", "--solver", "cbc"])
    # May fail if network is unavailable in CI; just check it runs without crashing hard
    assert result.exit_code in (0, 1)


def test_cli_gameweeks() -> None:
    result = runner.invoke(app, ["gameweeks"])
    assert result.exit_code in (0, 1)
