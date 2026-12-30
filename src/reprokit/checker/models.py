"""Core data models and protocols for ``reprokit check``."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any, Literal, Protocol

from reprokit.checker.evaluations import Evaluation, inspect_evaluation

Severity = Literal["info", "warning", "error"]
PresetMode = Literal["auto", "minimal", "paper"]
CheckPreset = Literal["minimal", "paper"]
OutputFormat = Literal["text", "json"]

VALID_PRESET_MODES: tuple[PresetMode, ...] = ("auto", "minimal", "paper")
VALID_OUTPUT_FORMATS: tuple[OutputFormat, ...] = ("text", "json")

SEVERITY_ORDER: dict[Severity, int] = {"error": 0, "warning": 1, "info": 2}


@dataclass(frozen=True)
class CheckResult:
    """Single diagnostic produced by a repository check rule."""

    rule_id: str
    severity: Severity
    message: str
    path: Path | None = None
    line: int | None = None
    hint: str | None = None

    def to_dict(self, root: Path) -> dict[str, Any]:
        """Serialize diagnostic to a JSON-friendly dict with root-relative POSIX path."""
        rel_path: str | None = None
        if self.path is not None:
            try:
                rel_path = self.path.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                rel_path = self.path.as_posix()
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "path": rel_path,
            "line": self.line,
            "hint": self.hint,
        }


@dataclass(frozen=True)
class CheckOptions:
    """Configuration options controlling a ``reprokit check`` run."""

    preset: PresetMode = "auto"
    strict: bool = False
    ignore: frozenset[str] = frozenset()
    max_file_mb: float = 20.0
    eval_json_paths: tuple[Path, ...] = ()
    require_eval: bool = False
    required_metrics: tuple[str, ...] = ()


@dataclass(frozen=True)
class CheckContext:
    """Resolved repository context shared across all check rules."""

    root: Path
    preset: CheckPreset
    preset_source: Literal["auto", "explicit"]
    options: CheckOptions
    is_git_repo: bool
    has_git: bool

    @cached_property
    def evaluations(self) -> tuple[Evaluation, ...]:
        """Discover once per run. Both RK6xx rules see the same file contents."""
        from reprokit.checker.collector import find_eval_json_files

        paths = find_eval_json_files(self.root, self.options.eval_json_paths, max_depth=4)
        return tuple(inspect_evaluation(path, self.options.required_metrics) for path in paths)


@dataclass(frozen=True)
class CheckReport:
    """Aggregated check report for a target repository."""

    root: Path
    results: list[CheckResult] = field(default_factory=list)
    preset: CheckPreset = "minimal"
    preset_source: Literal["auto", "explicit"] = "auto"
    strict: bool = False
    paper_hint: bool = False

    def summary_counts(self) -> dict[Severity, int]:
        counts: dict[Severity, int] = {"error": 0, "warning": 0, "info": 0}
        for item in self.results:
            counts[item.severity] += 1
        return counts

    @property
    def passed(self) -> bool:
        counts = self.summary_counts()
        if counts["error"] > 0:
            return False
        if self.strict and counts["warning"] > 0:
            return False
        return True

    def to_dict(self, version: str) -> dict[str, Any]:
        counts = self.summary_counts()
        return {
            "version": version,
            "root": str(self.root.resolve()),
            "preset": self.preset,
            "preset_source": self.preset_source,
            "strict": self.strict,
            "passed": self.passed,
            "summary": counts,
            "results": [item.to_dict(self.root) for item in self.results],
        }


class CheckRule(Protocol):
    """Protocol implemented by all static repository check rules."""

    rule_id: str
    description: str
    applies_to: tuple[CheckPreset, ...]

    def run(self, context: CheckContext) -> list[CheckResult]:
        """Inspect the target repository and return diagnostics."""
        ...
