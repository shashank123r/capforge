"""Packaging regression tests for the CapForge SDK.

Verifies that the installed wheel has all required runtime dependencies
so that CLI commands load without ``ModuleNotFoundError``.

This test suite catches bugs where a dependency used by the CLI (e.g.
``click``) is listed only under ``[project.optional-dependencies]`` or
``[project.optional-dependencies].dev`` but omitted from the core
``[project.dependencies]`` list in ``pyproject.toml``.
"""

from __future__ import annotations

from click.testing import CliRunner

import capforge.cli.main as cli_main
from capforge import __version__


class TestCLIEntryPoint:
    """Every CLI subcommand must import without ``ModuleNotFoundError``.

    The console entry point ``capforge = capforge.cli.main:cli`` is
    registered in ``pyproject.toml`` under ``[project.scripts]``.  If any
    dependency (notably ``click``) is missing at install time, the
    ``capforge`` binary silently fails after installation.

    These tests verify that every public CLI subcommand can be imported
    directly — they do not execute the commands.
    """

    # Each subcommand is registered via ``cli.add_command()`` in main.py.
    COMMANDS: tuple[str, ...] = (
        "keygen",
        "create",
        "verify",
        "info",
        "validate",
        "delegate",
    )

    def test_cli_group_imports(self) -> None:
        """``cli`` group callable must import without error."""
        assert callable(cli_main.cli)

    def test_every_command_imports(self) -> None:
        """Every registered subcommand function must be importable."""
        for cmd in self.COMMANDS:
            func = getattr(cli_main, cmd, None)
            assert func is not None, f"Command {cmd!r} not found in capforge.cli.main"
            assert callable(func)

    def test_cli_invocation_help(self) -> None:
        """``capforge --help`` must display help without error."""
        runner = CliRunner()
        result = runner.invoke(cli_main.cli, ["--help"])
        assert result.exit_code == 0, (
            f"capforge --help exited with code {result.exit_code}\n"
            f"stdout: {result.stdout}\n"
            f"stderr: {result.stderr}"
        )
        assert "CapForge" in result.stdout or "capforge" in result.stdout

    def test_each_subcommand_help(self) -> None:
        """``capforge <subcommand> --help`` must display help without error."""
        runner = CliRunner()
        for cmd in self.COMMANDS:
            result = runner.invoke(cli_main.cli, [cmd, "--help"])
            assert result.exit_code == 0, (
                f"capforge {cmd} --help exited with code {result.exit_code}\n"
                f"stdout: {result.stdout}\n"
                f"stderr: {result.stderr}"
            )

    def test_cli_shows_version(self) -> None:
        """``capforge --version`` must display the installed version."""
        runner = CliRunner()
        result = runner.invoke(cli_main.cli, ["--version"])
        assert result.exit_code == 0
        assert __version__ in result.stdout, (
            f"Expected version {__version__} in --version output, got: {result.stdout}"
        )
