"""RK4xx: Repository hygiene, tracked binary risk, and bulk artifact ignore checks."""

from __future__ import annotations

from pathlib import Path

from reprokit.checker.collector import (
    git_tracked_files,
    git_untracked_non_ignored_files,
    read_text_safely,
    walk_pruned_files,
)
from reprokit.checker.models import CheckContext, CheckPreset, CheckResult

ALL_PRESETS: tuple[CheckPreset, ...] = ("minimal", "paper")
PAPER_ONLY: tuple[CheckPreset, ...] = ("paper",)

ARTIFACT_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pt",
        ".pth",
        ".ckpt",
        ".safetensors",
        ".onnx",
        ".h5",
        ".hdf5",
        ".parquet",
    }
)


def _format_mb(size_bytes: int) -> str:
    return f"{size_bytes / (1024 * 1024):.1f} MB"


def _inspect_file_risk(path: Path, max_bytes: int) -> str | None:
    try:
        size = path.stat().st_size
    except OSError:
        return None
    suffix = path.suffix.lower()
    if size > max_bytes:
        return f"large file ({_format_mb(size)} > {_format_mb(max_bytes)})"
    if suffix in ARTIFACT_EXTENSIONS:
        return f"binary weight/data artifact ({suffix})"
    return None


class RK401TrackedLargeOrArtifactFiles:
    rule_id = "RK401"
    description = "Disallow large files or model/data binaries tracked by git."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        if not (context.is_git_repo and context.has_git):
            return []
        tracked = git_tracked_files(context.root)
        if tracked is None:
            return []

        max_bytes = int(context.options.max_file_mb * 1024 * 1024)
        results: list[CheckResult] = []
        for fpath in tracked:
            reason = _inspect_file_risk(fpath, max_bytes)
            if reason is not None:
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="error",
                        message=f"Git-tracked {reason}.",
                        path=fpath,
                        hint="Untrack large binaries with `git rm --cached` and host weights/datasets externally.",
                    )
                )
        return results


class RK402UnignoredLargeOrArtifactFiles:
    rule_id = "RK402"
    description = "Warn on unignored large files or weight/data artifacts in workspace."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        candidates: list[Path] | None = None
        if context.is_git_repo and context.has_git:
            candidates = git_untracked_non_ignored_files(context.root)
        if candidates is None:
            candidates = walk_pruned_files(
                context.root,
                respect_gitignore=True,
                max_files=5000,
            )

        max_bytes = int(context.options.max_file_mb * 1024 * 1024)
        results: list[CheckResult] = []
        for fpath in candidates:
            reason = _inspect_file_risk(fpath, max_bytes)
            if reason is not None:
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="warning",
                        message=f"Unignored {reason} in working directory.",
                        path=fpath,
                        hint="Add matching patterns to .gitignore or move artifacts into an ignored directory.",
                    )
                )
        return results


class RK403PaperGitignoreResearchDirs:
    rule_id = "RK403"
    description = "Paper .gitignore should ignore contents of data/, checkpoints/, and outputs/."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        gitignore = context.root / ".gitignore"
        if not gitignore.is_file():
            return []

        raw_text = read_text_safely(gitignore)
        if raw_text is None:
            return []
        lines = [
            line.strip().lstrip("/")
            for line in raw_text.splitlines()
            if line.strip()
            and not line.strip().startswith("#")
            and not line.strip().startswith("!")
        ]

        missing_dirs: list[str] = []
        for dirname in ("data", "checkpoints", "outputs"):
            covered = any(
                line in (dirname, f"{dirname}/", f"{dirname}/*") or line.startswith(f"{dirname}/*")
                for line in lines
            )
            if not covered:
                missing_dirs.append(f"{dirname}/")

        if missing_dirs:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message=(
                        ".gitignore does not ignore artifact directory contents: "
                        f"{', '.join(missing_dirs)}."
                    ),
                    path=gitignore,
                    hint="Ignore contents while keeping README/placeholder files (e.g. data/* and !data/README.md).",
                )
            ]
        return []


HYGIENE_RULES = (
    RK401TrackedLargeOrArtifactFiles(),
    RK402UnignoredLargeOrArtifactFiles(),
    RK403PaperGitignoreResearchDirs(),
)
