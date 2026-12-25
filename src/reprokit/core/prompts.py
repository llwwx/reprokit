"""Interactive questionary prompts for ``reprokit init``."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from reprokit.core.context import (
    VALID_LICENSES,
    ProjectContext,
    default_use_dl,
    normalize_license,
    normalize_preset,
    slugify,
    to_package_name,
    validate_package_name,
    validate_python_version,
)
from reprokit.core.git_utils import get_git_user_info


class PromptAbortedError(RuntimeError):
    """Raised when the user cancels interactive prompts."""


@dataclass(frozen=True)
class InitInputs:
    """Raw CLI inputs prior to interactive completion or non-interactive defaulting."""

    target_dir: Path | None = None
    name: str | None = None
    package: str | None = None
    preset: str | None = None
    description: str | None = None
    author: str | None = None
    email: str | None = None
    license_id: str | None = None
    python_version: str | None = None
    use_logging: bool | None = None
    use_config: bool | None = None
    use_tests: bool | None = None
    use_dl: bool | None = None
    init_git: bool | None = None
    paper_title: str | None = None
    venue: str | None = None
    repo_url: str | None = None


def _ask(prompt_obj: Any) -> Any:
    try:
        answer = prompt_obj.ask()
    except KeyboardInterrupt as exc:
        raise PromptAbortedError("Initialization cancelled by user.") from exc
    if answer is None:
        raise PromptAbortedError("Initialization cancelled by user.")
    return answer


def _validate_non_empty_project_name(text: str) -> bool | str:
    try:
        slugify(text)
    except ValueError as exc:
        return str(exc)
    return True


def _validate_pkg(text: str) -> bool | str:
    try:
        validate_package_name(text)
    except ValueError as exc:
        return str(exc)
    return True


def _validate_py(text: str) -> bool | str:
    try:
        validate_python_version(text)
    except ValueError as exc:
        return str(exc)
    return True


def render_summary_panel(context: ProjectContext, target_dir: Path, console: Console) -> None:
    """Print a concise summary table before or after generation."""
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Field", style="bold cyan", no_wrap=True)
    table.add_column("Value")

    table.add_row("Target directory", str(target_dir))
    table.add_row("Preset", context.preset)
    table.add_row("Project / Slug", f"{context.project_name} ({context.project_slug})")
    table.add_row("Package", context.package_name)
    table.add_row("Python", f">={context.python_version}")
    table.add_row(
        "Author",
        f"{context.author_name}" + (f" <{context.author_email}>" if context.author_email else ""),
    )
    table.add_row("License", context.license_id)
    modules = [
        f"logging={'on' if context.use_logging else 'off'}",
        f"config={'on' if context.use_config else 'off'}",
        f"tests={'on' if context.use_tests else 'off'}",
        f"dl={'on' if context.use_dl else 'off'}",
        f"git={'on' if context.init_git else 'off'}",
    ]
    table.add_row("Modules", ", ".join(modules))
    if context.preset == "paper":
        table.add_row("Paper title", context.paper_title)
        table.add_row("Venue", context.venue)
        table.add_row("Repository URL", context.repo_url)

    console.print(Panel(table, title="reprokit init summary", border_style="cyan"))


def collect_interactive(
    inputs: InitInputs,
    console: Console,
) -> tuple[ProjectContext, Path]:
    """Prompt only for unspecified fields and return ``(ProjectContext, target_dir)``."""
    git_name, git_email = get_git_user_info()

    # 1. Preset
    if inputs.preset is not None:
        preset = normalize_preset(inputs.preset)
    else:
        preset = _ask(
            questionary.select(
                "Select repository preset:",
                choices=[
                    questionary.Choice(
                        "minimal - Clean Python engineering layout (src, configs, scripts, tests, logging)",
                        value="minimal",
                    ),
                    questionary.Choice(
                        "paper   - Full research paper release layout (layered configs, REPRODUCE, MODEL_CARD, CITATION, eval.json)",
                        value="paper",
                    ),
                ],
                default="minimal",
            )
        )

    # 2. Project name & package name & description
    default_name = (
        inputs.target_dir.resolve().name if inputs.target_dir is not None else "my-research-project"
    )
    if inputs.name is not None:
        project_name = inputs.name
    else:
        project_name = _ask(
            questionary.text(
                "Project name:",
                default=default_name,
                validate=_validate_non_empty_project_name,
            )
        )

    slug = slugify(project_name)
    default_pkg = to_package_name(project_name)
    if inputs.package is not None:
        package_name = validate_package_name(inputs.package)
    else:
        package_name = _ask(
            questionary.text(
                "Python package name:",
                default=default_pkg,
                validate=_validate_pkg,
            )
        )

    if inputs.description is not None:
        description = inputs.description
    else:
        description = _ask(
            questionary.text(
                "One-line description:",
                default=f"Reproducible Python project for {project_name}.",
            )
        )

    # 3. Author, License, Python version
    if inputs.author is not None:
        author_name = inputs.author
    else:
        author_name = _ask(
            questionary.text(
                "Author name:",
                default=git_name or "Author Name",
            )
        )

    if inputs.email is not None:
        author_email = inputs.email
    else:
        author_email = _ask(
            questionary.text(
                "Author email (optional):",
                default=git_email,
            )
        )

    if inputs.license_id is not None:
        license_id = normalize_license(inputs.license_id)
    else:
        license_choices = [
            questionary.Choice("MIT", value="MIT"),
            questionary.Choice("Apache-2.0", value="Apache-2.0"),
            questionary.Choice("BSD-3-Clause", value="BSD-3-Clause"),
            questionary.Choice(
                "TBD (confirm with advisor/institution before release)",
                value="TBD",
            ),
        ]
        assert len(license_choices) == len(VALID_LICENSES)
        license_id = _ask(
            questionary.select(
                "Select license:",
                choices=license_choices,
                default="MIT",
            )
        )

    if inputs.python_version is not None:
        python_version = validate_python_version(inputs.python_version)
    else:
        python_version = _ask(
            questionary.text(
                "Minimum Python version (>=3.10):",
                default="3.10",
                validate=_validate_py,
            )
        )

    # 4. Paper metadata (only for paper preset)
    paper_title = inputs.paper_title
    venue = inputs.venue
    repo_url = inputs.repo_url
    if preset == "paper":
        if paper_title is None:
            paper_title = _ask(
                questionary.text(
                    "Paper title (can edit later):",
                    default=project_name,
                )
            )
        if venue is None:
            venue = _ask(
                questionary.text(
                    "Venue / Year (placeholder ok):",
                    default="Preprint / Under Review",
                )
            )
        if repo_url is None:
            repo_url = _ask(
                questionary.text(
                    "Repository URL (placeholder ok):",
                    default=f"https://github.com/<your-username>/{slug}",
                )
            )

    # 5. Optional modules checkbox (only ask for unspecified toggles)
    module_defaults: dict[str, tuple[str, bool, bool | None]] = {
        "logging": ("Structured logging (logger.py)", True, inputs.use_logging),
        "config": ("YAML config loader + --set CLI overrides", True, inputs.use_config),
        "tests": ("pytest starter test suite", True, inputs.use_tests),
        "dl": (
            "DL utilities (checkpoint.py + seed.py)",
            default_use_dl(preset),
            inputs.use_dl,
        ),
        "git": ("Initialize git repository (git init)", True, inputs.init_git),
    }

    unspecified_keys = [k for k, (_, _, explicit) in module_defaults.items() if explicit is None]
    resolved_modules: dict[str, bool] = {
        k: explicit for k, (_, _, explicit) in module_defaults.items() if explicit is not None
    }

    if unspecified_keys:
        choices = [
            questionary.Choice(
                title=module_defaults[key][0],
                value=key,
                checked=module_defaults[key][1],
            )
            for key in unspecified_keys
        ]
        selected = set(
            _ask(
                questionary.checkbox(
                    "Toggle optional modules (Space to toggle, Enter to confirm):",
                    choices=choices,
                )
            )
        )
        for key in unspecified_keys:
            resolved_modules[key] = key in selected

    target_dir = inputs.target_dir if inputs.target_dir is not None else Path.cwd() / slug

    context = ProjectContext.create(
        project_name=project_name,
        preset=preset,
        package_name=package_name,
        description=description,
        author_name=author_name,
        author_email=author_email,
        license_id=license_id,
        python_version=python_version,
        use_logging=resolved_modules["logging"],
        use_config=resolved_modules["config"],
        use_tests=resolved_modules["tests"],
        use_dl=resolved_modules["dl"],
        init_git=resolved_modules["git"],
        paper_title=paper_title,
        venue=venue,
        repo_url=repo_url,
    )

    render_summary_panel(context, target_dir.resolve(), console)
    confirmed = _ask(questionary.confirm("Proceed to generate project?", default=True))
    if not confirmed:
        raise PromptAbortedError("Initialization cancelled by user.")

    return context, target_dir
