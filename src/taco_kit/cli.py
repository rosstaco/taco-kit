"""taco-kit CLI - thin wrapper that registers commands."""

from __future__ import annotations

import typer
from rich import print as rprint

from taco_kit import __version__
from taco_kit.commands.init import init_cmd

app = typer.Typer(
    name="taco-kit",
    help="Install the RPI+V agent framework for VS Code Copilot and Copilot CLI.",
    no_args_is_help=True,
)


def version_callback(value: bool) -> None:
    if value:
        rprint(f"taco-kit version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", "-v", callback=version_callback, is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """taco-kit - Install the RPI+V agent framework."""


# Setup commands
app.command("init", rich_help_panel="Setup")(init_cmd)
