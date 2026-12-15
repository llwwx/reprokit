"""RK1xx: Repository governance and core structure rules."""

from __future__ import annotations

from reprokit.checker.collector import find_root_file, read_text_safely
from reprokit.checker.models import CheckContext, CheckPreset, CheckResult

ALL_PRESETS: tuple[CheckPreset, ...] = ("minimal", "paper")
PAPER_ONLY: tuple[CheckPreset, ...] = ("paper",)


class RK101ReadmeExists:
    rule_id = "RK101"
    description = "Root README.md must exist and be non-empty."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        readme = find_root_file(context.root, ("README.md", "README.rst", "README.txt"))
        if readme is None:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="error",
                    message="Missing root README.md.",
                    path=context.root / "README.md",
                    hint="Add a README.md explaining installation, usage, and reproduction steps.",
                )
            ]
        text = read_text_safely(readme)
        if text is None or not text.strip():
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="error",
                    message="Root README file is empty.",
                    path=readme,
                    hint="Populate README.md with setup, quick start, and project overview.",
                )
            ]
        return []


class RK102LicenseExists:
    rule_id = "RK102"
    description = "Root LICENSE file must exist and be non-empty."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        lic = find_root_file(context.root, ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"))
        if lic is None:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="error",
                    message="Missing root LICENSE file.",
                    path=context.root / "LICENSE",
                    hint="Add an approved open-source LICENSE (or a TBD placeholder pending review).",
                )
            ]
        text = read_text_safely(lic)
        if text is None or not text.strip():
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="error",
                    message="Root LICENSE file is empty.",
                    path=lic,
                    hint="Include license terms or a TBD notice in LICENSE.",
                )
            ]
        return []


class RK103GitignoreBasics:
    rule_id = "RK103"
    description = "Root .gitignore should exist with basic Python ignore entries."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        gitignore = context.root / ".gitignore"
        if not gitignore.is_file():
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="Missing root .gitignore file.",
                    path=gitignore,
                    hint="Add a .gitignore excluding __pycache__/, virtualenvs, and build outputs.",
                )
            ]
        text = read_text_safely(gitignore)
        if text is None:
            return []
        has_python_rule = any(
            token in text for token in ("__pycache__", "*.py[cod]", "*.pyc")
        )
        if not has_python_rule:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message=".gitignore does not include basic Python cache ignores (e.g. __pycache__/).",
                    path=gitignore,
                    hint="Add __pycache__/ and *.py[cod] to .gitignore.",
                )
            ]
        return []


class RK104DependencyManifest:
    rule_id = "RK104"
    description = "Repository should declare dependencies/environment."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        candidates = (
            "pyproject.toml",
            "requirements.txt",
            "environment.yml",
            "environment.yaml",
            "uv.lock",
            "poetry.lock",
            "setup.py",
            "setup.cfg",
        )
        if find_root_file(context.root, candidates) is not None:
            return []
        if any(context.root.glob("requirements*.txt")):
            return []
        return [
            CheckResult(
                rule_id=self.rule_id,
                severity="warning",
                message="No dependency or environment manifest found at repository root.",
                path=context.root,
                hint="Add pyproject.toml, requirements.txt, or environment.yml to pin dependencies.",
            )
        ]


class RK105ReproduceGuideExists:
    rule_id = "RK105"
    description = "Paper repository must include REPRODUCE.md."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        guide = find_root_file(context.root, ("REPRODUCE.md",))
        guide_text = read_text_safely(guide) if guide is not None else None
        if guide is None or guide_text is None or not guide_text.strip():
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="error",
                    message="Missing or empty REPRODUCE.md for paper repository.",
                    path=context.root / "REPRODUCE.md",
                    hint="Document hardware, environment versions, data paths, and per-table commands in REPRODUCE.md.",
                )
            ]
        return []


class RK106CitationFile:
    rule_id = "RK106"
    description = "Paper repository should include a valid CITATION.cff."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        cff = find_root_file(context.root, ("CITATION.cff",))
        if cff is None:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="Missing CITATION.cff for paper repository.",
                    path=context.root / "CITATION.cff",
                    hint="Add CITATION.cff with cff-version, title, and authors so GitHub displays a Cite button.",
                )
            ]
        text = read_text_safely(cff)
        if text is None:
            return []
        missing = [
            key
            for key in ("cff-version:", "title:", "authors:")
            if key not in text
        ]
        if missing:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message=f"CITATION.cff is missing required keys: {', '.join(missing)}.",
                    path=cff,
                    hint="Ensure CITATION.cff defines cff-version, title, and authors.",
                )
            ]
        return []


class RK107ModelCardExists:
    rule_id = "RK107"
    description = "Paper repository should include MODEL_CARD.md."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        card = find_root_file(context.root, ("MODEL_CARD.md",))
        card_text = read_text_safely(card) if card is not None else None
        if card is None or card_text is None or not card_text.strip():
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="Missing or empty MODEL_CARD.md for paper repository.",
                    path=context.root / "MODEL_CARD.md",
                    hint="Add MODEL_CARD.md covering intended use, training data, metrics, and limitations.",
                )
            ]
        return []


class RK108LayeredLayout:
    rule_id = "RK108"
    description = "Paper repository should separate entrypoints/configs from library code."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        has_configs = (context.root / "configs").is_dir()
        has_scripts = (context.root / "scripts").is_dir()
        has_src = (context.root / "src").is_dir()

        if has_configs or has_scripts:
            return []

        if not has_src and (
            (context.root / "main.py").is_file() or any(context.root.glob("*.ipynb"))
        ):
            msg = (
                "Repository appears to keep code in root main.py or notebooks without "
                "configs/ or scripts/ separation."
            )
        else:
            msg = "Missing both configs/ and scripts/ directories for layered experiment management."

        return [
            CheckResult(
                rule_id=self.rule_id,
                severity="warning",
                message=msg,
                path=context.root,
                hint="Organize experiments under configs/, runnable entrypoints under scripts/, and core code under src/.",
            )
        ]


STRUCTURE_RULES = (
    RK101ReadmeExists(),
    RK102LicenseExists(),
    RK103GitignoreBasics(),
    RK104DependencyManifest(),
    RK105ReproduceGuideExists(),
    RK106CitationFile(),
    RK107ModelCardExists(),
    RK108LayeredLayout(),
)
