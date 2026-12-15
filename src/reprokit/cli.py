"""Top-level Typer CLI application for reprokit."""

from __future__ import annotations

import typer

from reprokit import __version__
from reprokit.commands.check_cmd import _ensure_safe_stdio, check_command
from reprokit.commands.init_cmd import init_command

app = typer.Typer(
    name="reprokit",
    help="Lightweight CLI scaffold for reproducible Python & research paper repositories.",
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"reprokit {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show reprokit version and exit.",
    ),
) -> None:
    """reprokit command line interface."""
    _ensure_safe_stdio()


app.command(name="init")(init_command)
app.command(name="check")(check_command)


if __name__ == "__main__":
    app()
