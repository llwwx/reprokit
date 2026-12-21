"""Template rendering engine with importlib.resources loading and overlay support."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from jinja2 import Environment, StrictUndefined

from reprokit.core.context import ProjectContext
from reprokit.core.presets import TemplateEntry, build_manifest


class TargetDirectoryNotEmptyError(RuntimeError):
    """Raised when attempting to scaffold into a non-empty directory without --force."""


class TemplateDirNotFoundError(FileNotFoundError):
    """Raised when --template-dir does not exist or is not a directory."""


@dataclass(frozen=True)
class RenderResult:
    """Summary of files generated during scaffolding."""

    target_dir: Path
    generated_files: list[str] = field(default_factory=list)
    overridden_files: list[str] = field(default_factory=list)


def _is_posix() -> bool:
    """Return True on non-Windows platforms where POSIX execute bits apply."""
    return os.name != "nt"


def _create_jinja_env() -> Environment:
    return Environment(
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _read_builtin_template(template_rel_path: str) -> str:
    """Load a built-in template text via importlib.resources."""
    root = resources.files("reprokit.templates")
    resource = root.joinpath(*template_rel_path.split("/"))
    return resource.read_text(encoding="utf-8")


def _resolve_external_override(
    template_dir: Path,
    entry: TemplateEntry,
    resolved_output: str,
) -> tuple[str, bool] | None:
    """Look up a user override by target output relative path.

    Returns ``(content, is_template)`` if an override file is found, otherwise ``None``.
    """
    candidates: list[tuple[str, bool]] = [
        (f"{resolved_output}.j2", True),
        (resolved_output, False),
    ]
    if resolved_output != entry.output_path:
        candidates.extend(
            [
                (f"{entry.output_path}.j2", True),
                (entry.output_path, False),
            ]
        )

    for rel_candidate, is_template in candidates:
        candidate_path = template_dir.joinpath(*rel_candidate.split("/"))
        if candidate_path.is_file():
            return candidate_path.read_text(encoding="utf-8"), is_template
    return None


def _render_entry(
    env: Environment,
    entry: TemplateEntry,
    resolved_output: str,
    template_vars: dict[str, Any],
    template_dir: Path | None,
) -> tuple[str, bool]:
    """Return ``(rendered_content, was_overridden)`` for a single manifest entry."""
    overridden = False
    raw_content: str
    is_template: bool

    if template_dir is not None:
        override = _resolve_external_override(template_dir, entry, resolved_output)
        if override is not None:
            raw_content, is_template = override
            overridden = True
        else:
            raw_content = _read_builtin_template(entry.template_path)
            is_template = entry.is_template
    else:
        raw_content = _read_builtin_template(entry.template_path)
        is_template = entry.is_template

    if is_template:
        template = env.from_string(raw_content)
        rendered = template.render(**template_vars)
    else:
        rendered = raw_content

    if entry.lf_only:
        rendered = rendered.replace("\r\n", "\n").replace("\r", "\n")

    return rendered, overridden


def render_project(
    context: ProjectContext,
    target_dir: Path,
    *,
    template_dir: Path | None = None,
    force: bool = False,
) -> RenderResult:
    """Render all template files for ``context`` into ``target_dir``."""
    resolved_target = target_dir.resolve()
    if resolved_target.exists():
        if not resolved_target.is_dir():
            raise TargetDirectoryNotEmptyError(
                f"Target path '{resolved_target}' already exists and is not a directory."
            )
        if any(resolved_target.iterdir()) and not force:
            raise TargetDirectoryNotEmptyError(
                f"Target directory '{resolved_target}' is not empty. "
                "Use --force to allow writing into a non-empty directory."
            )

    resolved_template_dir: Path | None = None
    if template_dir is not None:
        resolved_template_dir = template_dir.resolve()
        if not resolved_template_dir.is_dir():
            raise TemplateDirNotFoundError(
                f"Template directory does not exist or is not a directory: '{resolved_template_dir}'."
            )

    env = _create_jinja_env()
    manifest = build_manifest(context)
    template_vars = context.to_template_vars()

    # --force authorizes overwriting files in the target, not following a
    # pre-existing symlink/junction to a different directory. Check every
    # output before writing anything so a late collision leaves no partial tree.
    for entry in manifest:
        output_rel = entry.resolve_output_path(context.package_name)
        destination = resolved_target.joinpath(*output_rel.split("/"))
        if not destination.resolve().is_relative_to(resolved_target):
            raise ValueError(f"Template output escapes target directory: {output_rel}")

    resolved_target.mkdir(parents=True, exist_ok=True)
    generated_files: list[str] = []
    overridden_files: list[str] = []

    for entry in manifest:
        output_rel = entry.resolve_output_path(context.package_name)
        content, was_overridden = _render_entry(
            env=env,
            entry=entry,
            resolved_output=output_rel,
            template_vars=template_vars,
            template_dir=resolved_template_dir,
        )
        destination = resolved_target.joinpath(*output_rel.split("/"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)

        if (entry.executable or output_rel.endswith(".sh")) and _is_posix():
            os.chmod(destination, 0o755)

        generated_files.append(output_rel)
        if was_overridden:
            overridden_files.append(output_rel)

    return RenderResult(
        target_dir=resolved_target,
        generated_files=generated_files,
        overridden_files=overridden_files,
    )
