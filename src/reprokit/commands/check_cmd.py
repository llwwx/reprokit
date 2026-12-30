"""Implementation of the ``reprokit check`` subcommand."""

from __future__ import annotations

import json
import sys
from itertools import groupby
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

from reprokit import __version__
from reprokit.checker import (
    RULE_DESCRIPTIONS,
    VALID_OUTPUT_FORMATS,
    VALID_PRESET_MODES,
    CheckOptions,
    CheckReport,
    Severity,
    run_checks,
)

DEFAULT_MAX_PER_RULE = 5

_SEVERITY_STYLES: dict[Severity, tuple[str, str]] = {
    "error": ("ERROR", "bold red"),
    "warning": ("WARN", "bold yellow"),
    "info": ("INFO", "cyan"),
}


def _ensure_safe_stdio() -> None:
    """Ensure stdout/stderr never raise UnicodeEncodeError under redirected Windows pipes."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            encoding = (getattr(stream, "encoding", "") or "").lower()
            try:
                if encoding not in ("utf-8", "utf8"):
                    reconfigure(encoding="utf-8", errors="replace")
                else:
                    reconfigure(errors="replace")
            except (OSError, ValueError, AttributeError):
                pass


def _write_json_stdout(payload: dict[str, object]) -> None:
    """Write pure JSON to stdout without ANSI codes or encoding failures."""
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    try:
        sys.stdout.write(text)
    except UnicodeEncodeError:
        sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=True) + "\n")


def _make_console(*, stderr: bool = False) -> Console:
    return Console(stderr=stderr, safe_box=True)


def _format_location(root: Path, path: Path | None, line: int | None) -> str:
    if path is None:
        return ""
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        rel = path.as_posix()
    if line is not None:
        return f"{rel}:{line}"
    return rel


def _render_text_report(report: CheckReport, *, verbose: bool = False) -> None:
    out_console = _make_console(stderr=False)
    counts = report.summary_counts()
    preset_label = (
        f"{report.preset} (auto)"
        if report.preset_source == "auto"
        else f"{report.preset} (explicit)"
    )
    mode_label = "strict (warnings fail)" if report.strict else "standard"

    if not report.passed:
        status_text = "[bold red]FAIL[/bold red]"
        border_style = "red"
    elif counts["warning"] > 0:
        status_text = "[bold yellow]PASS (with warnings)[/bold yellow]"
        border_style = "yellow"
    else:
        status_text = "[bold green]PASS[/bold green]"
        border_style = "green"

    summary_lines = [
        f"Target:  {escape(str(report.root))}",
        f"Preset:  {preset_label}    Mode: {mode_label}",
        (
            f"Summary: [bold red]{counts['error']} error(s)[/bold red], "
            f"[bold yellow]{counts['warning']} warning(s)[/bold yellow], "
            f"[cyan]{counts['info']} info[/cyan]    Status: {status_text}"
        ),
    ]
    if report.paper_hint:
        summary_lines.append(
            "[dim]Tip: Paper-like structure detected; run with '--preset paper' "
            "for full paper-release checks.[/dim]"
        )

    out_console.print(
        Panel("\n".join(summary_lines), title="reprokit check", border_style=border_style)
    )

    if not report.results:
        out_console.print("[green]No issues detected.[/green]")
        return

    for (severity, rule_id), group_iter in groupby(
        report.results,
        key=lambda item: (item.severity, item.rule_id),
    ):
        items = list(group_iter)
        total = len(items)
        label, style = _SEVERITY_STYLES[severity]
        desc = RULE_DESCRIPTIONS.get(rule_id, "").rstrip(".")
        noun = "match" if total == 1 else "matches"
        header = (
            f"[{style}][{label}][/{style}] [bold]{rule_id}[/bold] - {escape(desc)} ({total} {noun})"
            if desc
            else f"[{style}][{label}][/{style}] [bold]{rule_id}[/bold] ({total} {noun})"
        )
        out_console.print("")
        out_console.print(header, soft_wrap=True, overflow="ignore", crop=False)

        shared_hint = next((item.hint for item in items if item.hint), None)
        if shared_hint:
            out_console.print(
                f"  [dim]Hint: {escape(shared_hint)}[/dim]",
                soft_wrap=True,
                overflow="ignore",
                crop=False,
            )

        shown = items if verbose else items[:DEFAULT_MAX_PER_RULE]
        for item in shown:
            location = _format_location(report.root, item.path, item.line)
            if location:
                line_text = f"  - [bold]{escape(location)}[/bold]: {escape(item.message)}"
            else:
                line_text = f"  - {escape(item.message)}"
            out_console.print(line_text, soft_wrap=True, overflow="ignore", crop=False)

        remaining = total - len(shown)
        if remaining > 0:
            out_console.print(
                f"  [dim]... and {remaining} more (use --verbose or --format json to see all)[/dim]",
                soft_wrap=True,
                overflow="ignore",
                crop=False,
            )


def check_command(
    target_dir: Path = typer.Argument(
        Path("."),
        help="Path to the repository to inspect.",
    ),
    preset: str = typer.Option(
        "auto",
        "--preset",
        "-p",
        help="Check profile: auto, minimal, or paper.",
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Treat warnings as failures (exit code 1).",
    ),
    ignore: Optional[list[str]] = typer.Option(
        None,
        "--ignore",
        "-i",
        help="Rule ID to ignore (repeatable, e.g. --ignore RK502).",
    ),
    output_format: str = typer.Option(
        "text",
        "--format",
        "-f",
        help="Output format: text or json.",
    ),
    max_file_mb: float = typer.Option(
        20.0,
        "--max-file-mb",
        help="Large file threshold in MB for RK401/RK402.",
    ),
    eval_json: Optional[list[Path]] = typer.Option(
        None,
        "--eval-json",
        help="Additional eval.json file(s) to validate against RK601/RK602.",
    ),
    require_eval: bool = typer.Option(
        False,
        "--require-eval",
        help="Fail RK601 when no evaluation file is found.",
    ),
    require_metric: Optional[list[str]] = typer.Option(
        None,
        "--require-metric",
        help="Require a finite numeric metric in every evaluation (repeatable, implies --require-eval).",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Show all findings per rule instead of collapsing after 5 matches.",
    ),
) -> None:
    """Run static reproducibility and hygiene checks on a repository."""
    _ensure_safe_stdio()
    err_console = _make_console(stderr=True)

    norm_format = output_format.strip().lower()
    if norm_format not in VALID_OUTPUT_FORMATS:
        err_console.print(
            f"[bold red]Error:[/bold red] Unsupported --format '{output_format}'. "
            f"Choose from: {', '.join(VALID_OUTPUT_FORMATS)}."
        )
        raise typer.Exit(code=2)

    norm_preset = preset.strip().lower()
    if norm_preset not in VALID_PRESET_MODES:
        err_console.print(
            f"[bold red]Error:[/bold red] Unsupported --preset '{preset}'. "
            f"Choose from: {', '.join(VALID_PRESET_MODES)}."
        )
        raise typer.Exit(code=2)

    options = CheckOptions(
        preset=norm_preset,  # type: ignore[arg-type]
        strict=strict,
        ignore=frozenset(ignore or ()),
        max_file_mb=max_file_mb,
        eval_json_paths=tuple(eval_json or ()),
        require_eval=require_eval,
        required_metrics=tuple(require_metric or ()),
    )

    try:
        report = run_checks(target_dir, options)
    except (FileNotFoundError, ValueError) as exc:
        err_console.print(f"[bold red]Error:[/bold red] {escape(str(exc))}")
        raise typer.Exit(code=2) from exc

    if norm_format == "json":
        _write_json_stdout(report.to_dict(__version__))
    else:
        _render_text_report(report, verbose=verbose)

    if not report.passed:
        raise typer.Exit(code=1)
