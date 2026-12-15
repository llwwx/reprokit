"""Implementation of the ``reprokit init`` subcommand."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.tree import Tree

from reprokit.core.context import ProjectContext, default_use_dl, normalize_preset, slugify
from reprokit.core.git_utils import get_git_user_info, init_git_repo
from reprokit.core.prompts import InitInputs, PromptAbortedError, collect_interactive
from reprokit.core.renderer import (
    TargetDirectoryNotEmptyError,
    TemplateDirNotFoundError,
    render_project,
)

console = Console()


def _resolve_non_interactive(inputs: InitInputs) -> tuple[ProjectContext, Path]:
    """Build ``ProjectContext`` and target path in ``--yes`` mode without prompting."""
    if inputs.target_dir is None and inputs.name is None:
        raise ValueError(
            "In non-interactive (--yes) mode, you must specify either TARGET_DIR or --name."
        )

    preset = normalize_preset(inputs.preset or "minimal")
    git_name, git_email = get_git_user_info()

    project_name = (
        inputs.name
        if inputs.name is not None
        else inputs.target_dir.resolve().name  # type: ignore[union-attr]
    )

    context = ProjectContext.create(
        project_name=project_name,
        preset=preset,
        package_name=inputs.package,
        description=inputs.description,
        author_name=inputs.author if inputs.author is not None else git_name,
        author_email=inputs.email if inputs.email is not None else git_email,
        license_id=inputs.license_id or "MIT",
        python_version=inputs.python_version or "3.10",
        use_logging=True if inputs.use_logging is None else inputs.use_logging,
        use_config=True if inputs.use_config is None else inputs.use_config,
        use_tests=True if inputs.use_tests is None else inputs.use_tests,
        use_dl=default_use_dl(preset) if inputs.use_dl is None else inputs.use_dl,
        init_git=True if inputs.init_git is None else inputs.init_git,
        paper_title=inputs.paper_title,
        venue=inputs.venue,
        repo_url=inputs.repo_url,
    )

    target_dir = (
        inputs.target_dir
        if inputs.target_dir is not None
        else Path.cwd() / slugify(context.project_name)
    )
    return context, target_dir


def _print_generated_tree(
    target_dir: Path,
    generated_files: list[str],
    overridden_files: list[str],
) -> None:
    overridden_set = set(overridden_files)
    root_tree = Tree(f"[bold green]{target_dir.name}/[/bold green]")
    nodes: dict[tuple[str, ...], Tree] = {(): root_tree}

    for rel in sorted(generated_files):
        parts = rel.split("/")
        for depth in range(1, len(parts)):
            key = tuple(parts[:depth])
            if key not in nodes:
                parent = nodes[key[:-1]]
                nodes[key] = parent.add(f"[bold cyan]{parts[depth - 1]}/[/bold cyan]")
        parent = nodes[tuple(parts[:-1])]
        label = parts[-1]
        if rel in overridden_set:
            label = f"{label} [yellow](custom template)[/yellow]"
        parent.add(label)

    console.print(root_tree)


def _print_next_steps(context: ProjectContext, target_dir: Path) -> None:
    steps = [f"cd {target_dir}"]
    if context.use_config:
        steps.append('pip install -e ".[dev]"  # or: uv pip install -e ".[dev]"')
    else:
        steps.append('pip install -e ".[dev]"')
    steps.append(f"python -m {context.package_name}.main")
    if context.use_tests:
        steps.append("pytest")

    console.print(
        Panel(
            "\n".join(steps),
            title="Next steps",
            border_style="green",
        )
    )


def init_command(
    target_dir: Optional[Path] = typer.Argument(
        None,
        help="Target directory for the generated project (defaults to ./<project-slug>).",
    ),
    name: Optional[str] = typer.Option(
        None, "--name", "-n", help="Project name (e.g. my-vision-exp)."
    ),
    package: Optional[str] = typer.Option(
        None, "--package", help="Python package name (snake_case, auto-derived from --name)."
    ),
    preset: Optional[str] = typer.Option(
        None, "--preset", "-p", help="Repository preset: minimal or paper."
    ),
    description: Optional[str] = typer.Option(
        None, "--description", "-d", help="One-line project description."
    ),
    author: Optional[str] = typer.Option(
        None, "--author", help="Author name (defaults to git config user.name)."
    ),
    email: Optional[str] = typer.Option(
        None, "--email", help="Author email (defaults to git config user.email)."
    ),
    license_id: Optional[str] = typer.Option(
        None,
        "--license",
        help="License identifier: MIT, Apache-2.0, BSD-3-Clause, or TBD.",
    ),
    python_version: Optional[str] = typer.Option(
        None, "--python-version", help="Minimum Python version (>=3.10)."
    ),
    logging_enabled: Optional[bool] = typer.Option(
        None, "--logging/--no-logging", help="Include structured logging module."
    ),
    config_enabled: Optional[bool] = typer.Option(
        None, "--config/--no-config", help="Include YAML config loader and CLI override module."
    ),
    tests_enabled: Optional[bool] = typer.Option(
        None, "--tests/--no-tests", help="Include pytest starter tests."
    ),
    dl_enabled: Optional[bool] = typer.Option(
        None,
        "--dl/--no-dl",
        help="Include DL checkpoint & seed utilities (default: off for minimal, on for paper).",
    ),
    git_enabled: Optional[bool] = typer.Option(
        None, "--git/--no-git", help="Run git init in the generated directory."
    ),
    paper_title: Optional[str] = typer.Option(
        None, "--paper-title", help="[paper] Paper title."
    ),
    venue: Optional[str] = typer.Option(
        None, "--venue", help="[paper] Target venue / year placeholder."
    ),
    repo_url: Optional[str] = typer.Option(
        None, "--repo-url", help="[paper] Repository URL placeholder."
    ),
    template_dir: Optional[Path] = typer.Option(
        None,
        "--template-dir",
        help="External template directory matching target output relative paths.",
    ),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Non-interactive mode; use CLI options and defaults."
    ),
    force: bool = typer.Option(
        False, "--force", "-f", help="Allow writing into an existing non-empty directory."
    ),
) -> None:
    """Initialize a new reproducible Python or research paper repository."""
    inputs = InitInputs(
        target_dir=target_dir,
        name=name,
        package=package,
        preset=preset,
        description=description,
        author=author,
        email=email,
        license_id=license_id,
        python_version=python_version,
        use_logging=logging_enabled,
        use_config=config_enabled,
        use_tests=tests_enabled,
        use_dl=dl_enabled,
        init_git=git_enabled,
        paper_title=paper_title,
        venue=venue,
        repo_url=repo_url,
    )

    try:
        if yes:
            context, resolved_target = _resolve_non_interactive(inputs)
        else:
            context, resolved_target = collect_interactive(inputs, console)

        result = render_project(
            context=context,
            target_dir=resolved_target,
            template_dir=template_dir,
            force=force,
        )
    except PromptAbortedError as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(code=1) from exc
    except (ValueError, TargetDirectoryNotEmptyError, TemplateDirNotFoundError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(
        f"[bold green]Created {context.preset} project[/bold green] "
        f"[cyan]{context.project_name}[/cyan] at [bold]{result.target_dir}[/bold]"
    )
    _print_generated_tree(result.target_dir, result.generated_files, result.overridden_files)

    if context.init_git:
        ok, message = init_git_repo(result.target_dir)
        style = "green" if ok else "yellow"
        console.print(f"[{style}]git:[/{style}] {message}")

    _print_next_steps(context, result.target_dir)
