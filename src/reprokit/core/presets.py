"""Preset definitions and template file manifests."""

from __future__ import annotations

from dataclasses import dataclass

from reprokit.core.context import ProjectContext


@dataclass(frozen=True)
class TemplateEntry:
    """Mapping from a built-in template path to a rendered output relative path."""

    template_path: str
    output_path: str
    is_template: bool = True
    lf_only: bool = False
    executable: bool = False

    def resolve_output_path(self, package_name: str) -> str:
        """Substitute ``__package_name__`` in the output relative POSIX path."""
        return self.output_path.replace("__package_name__", package_name)


def build_manifest(context: ProjectContext) -> list[TemplateEntry]:
    """Build the ordered list of files to generate for ``context``."""
    entries: list[TemplateEntry] = [
        TemplateEntry("common/gitignore.j2", ".gitignore"),
        TemplateEntry("common/LICENSE.j2", "LICENSE"),
        TemplateEntry("common/pyproject.toml.j2", "pyproject.toml"),
        TemplateEntry(
            "common/src/__package_name__/__init__.py.j2",
            "src/__package_name__/__init__.py",
        ),
    ]

    if context.preset == "minimal":
        entries.extend(
            [
                TemplateEntry("minimal/README.md.j2", "README.md"),
                TemplateEntry(
                    "minimal/scripts/run.sh.j2",
                    "scripts/run.sh",
                    lf_only=True,
                    executable=True,
                ),
                TemplateEntry(
                    "minimal/src/__package_name__/main.py.j2",
                    "src/__package_name__/main.py",
                ),
            ]
        )
        if context.use_config:
            entries.append(
                TemplateEntry("minimal/configs/default.yaml.j2", "configs/default.yaml")
            )
    else:
        entries.extend(
            [
                TemplateEntry("paper/README.md.j2", "README.md"),
                TemplateEntry("paper/REPRODUCE.md.j2", "REPRODUCE.md"),
                TemplateEntry("paper/MODEL_CARD.md.j2", "MODEL_CARD.md"),
                TemplateEntry("paper/CITATION.cff.j2", "CITATION.cff"),
                TemplateEntry(
                    "paper/github/ISSUE_TEMPLATE/bug_report.md.j2",
                    ".github/ISSUE_TEMPLATE/bug_report.md",
                ),
                TemplateEntry(
                    "paper/github/ISSUE_TEMPLATE/reproduction.md.j2",
                    ".github/ISSUE_TEMPLATE/reproduction.md",
                ),
                TemplateEntry(
                    "paper/scripts/train.sh.j2",
                    "scripts/train.sh",
                    lf_only=True,
                    executable=True,
                ),
                TemplateEntry(
                    "paper/scripts/eval.sh.j2",
                    "scripts/eval.sh",
                    lf_only=True,
                    executable=True,
                ),
                TemplateEntry(
                    "paper/scripts/reproduce_table1.sh.j2",
                    "scripts/reproduce_table1.sh",
                    lf_only=True,
                    executable=True,
                ),
                TemplateEntry("paper/data/README.md.j2", "data/README.md"),
                TemplateEntry("paper/checkpoints/README.md.j2", "checkpoints/README.md"),
                TemplateEntry("paper/outputs/.gitkeep", "outputs/.gitkeep", is_template=False),
                TemplateEntry("paper/docs/.gitkeep", "docs/.gitkeep", is_template=False),
                TemplateEntry("paper/assets/.gitkeep", "assets/.gitkeep", is_template=False),
                TemplateEntry(
                    "paper/src/__package_name__/main.py.j2",
                    "src/__package_name__/main.py",
                ),
                TemplateEntry(
                    "paper/src/__package_name__/eval_io.py.j2",
                    "src/__package_name__/eval_io.py",
                ),
            ]
        )
        if context.use_config:
            entries.extend(
                [
                    TemplateEntry("paper/configs/default.yaml.j2", "configs/default.yaml"),
                    TemplateEntry(
                        "paper/configs/model/default.yaml.j2", "configs/model/default.yaml"
                    ),
                    TemplateEntry(
                        "paper/configs/data/default.yaml.j2", "configs/data/default.yaml"
                    ),
                    TemplateEntry(
                        "paper/configs/train/default.yaml.j2", "configs/train/default.yaml"
                    ),
                    TemplateEntry(
                        "paper/configs/experiments/table1_main.yaml.j2",
                        "configs/experiments/table1_main.yaml",
                    ),
                ]
            )

    # Optional modules shared by minimal & paper
    if context.use_logging:
        entries.append(
            TemplateEntry("modules/logger.py.j2", "src/__package_name__/logger.py")
        )
    if context.use_config:
        entries.append(
            TemplateEntry("modules/config.py.j2", "src/__package_name__/config.py")
        )
    if context.use_dl:
        entries.extend(
            [
                TemplateEntry("modules/seed.py.j2", "src/__package_name__/seed.py"),
                TemplateEntry(
                    "modules/checkpoint.py.j2", "src/__package_name__/checkpoint.py"
                ),
            ]
        )

    if context.use_tests:
        entries.append(TemplateEntry("modules/tests/test_smoke.py.j2", "tests/test_smoke.py"))
        if context.use_config:
            entries.append(
                TemplateEntry("modules/tests/test_config.py.j2", "tests/test_config.py")
            )
        if context.use_logging:
            entries.append(
                TemplateEntry("modules/tests/test_logger.py.j2", "tests/test_logger.py")
            )
        if context.use_dl:
            entries.append(TemplateEntry("modules/tests/test_dl.py.j2", "tests/test_dl.py"))
        if context.preset == "paper":
            entries.append(
                TemplateEntry("paper/tests/test_eval_io.py.j2", "tests/test_eval_io.py")
            )

    return entries
