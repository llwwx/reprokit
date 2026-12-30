"""Rule registry and execution runner for ``reprokit check``."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path
from typing import Literal

from reprokit.checker.collector import (
    detect_preset,
    has_git_executable,
    has_paper_like_signals,
    is_git_repository,
)
from reprokit.checker.models import (
    SEVERITY_ORDER,
    VALID_PRESET_MODES,
    CheckContext,
    CheckOptions,
    CheckPreset,
    CheckReport,
    CheckResult,
    CheckRule,
)
from reprokit.checker.rules import (
    CODE_SMELL_RULES,
    EVAL_CONTRACT_RULES,
    HYGIENE_RULES,
    README_RULES,
    RELEASE_RULES,
    STRUCTURE_RULES,
)

ALL_RULES: tuple[CheckRule, ...] = (
    *STRUCTURE_RULES,
    *README_RULES,
    *CODE_SMELL_RULES,
    *HYGIENE_RULES,
    *RELEASE_RULES,
    *EVAL_CONTRACT_RULES,
)

VALID_RULE_IDS: frozenset[str] = frozenset(rule.rule_id for rule in ALL_RULES)
RULE_DESCRIPTIONS: dict[str, str] = {rule.rule_id: rule.description for rule in ALL_RULES}


def _sort_key(item: CheckResult) -> tuple[int, str, str, int]:
    return (
        SEVERITY_ORDER[item.severity],
        item.rule_id,
        item.path.as_posix() if item.path is not None else "",
        item.line if item.line is not None else 0,
    )


def run_checks(root: Path, options: CheckOptions | None = None) -> CheckReport:
    """Run all applicable static reproducibility rules against ``root``."""
    resolved_root = root.resolve()
    if not resolved_root.exists() or not resolved_root.is_dir():
        raise FileNotFoundError(
            f"Target directory does not exist or is not a directory: '{resolved_root}'."
        )

    opts = options or CheckOptions()
    if opts.preset not in VALID_PRESET_MODES:
        raise ValueError(
            f"Unsupported preset '{opts.preset}'. Choose from: {', '.join(VALID_PRESET_MODES)}."
        )
    if not math.isfinite(opts.max_file_mb * 1024 * 1024) or opts.max_file_mb <= 0:
        raise ValueError("--max-file-mb must give a positive, finite size in bytes.")

    normalized_ignore = frozenset(rid.strip().upper() for rid in opts.ignore if rid.strip())
    unknown_ids = sorted(normalized_ignore - VALID_RULE_IDS)
    if unknown_ids:
        raise ValueError(
            f"Unknown rule ID(s) in --ignore: {', '.join(unknown_ids)}. "
            f"Valid IDs: {', '.join(sorted(VALID_RULE_IDS))}."
        )

    metrics = tuple(dict.fromkeys(name.strip() for name in opts.required_metrics))
    if "" in metrics:
        raise ValueError("--require-metric needs a non-empty metric name.")
    if (opts.require_eval or metrics) and "RK601" in normalized_ignore:
        raise ValueError("Cannot ignore RK601 while requiring evaluations or metrics.")

    for eval_path in opts.eval_json_paths:
        if not eval_path.is_file():
            raise FileNotFoundError(f"Specified --eval-json file does not exist: '{eval_path}'.")

    preset: CheckPreset
    preset_source: Literal["auto", "explicit"]
    if opts.preset == "auto":
        preset = detect_preset(resolved_root)
        preset_source = "auto"
    else:
        preset = opts.preset
        preset_source = "explicit"

    context = CheckContext(
        root=resolved_root,
        preset=preset,
        preset_source=preset_source,
        options=replace(opts, ignore=normalized_ignore, required_metrics=metrics),
        is_git_repo=is_git_repository(resolved_root),
        has_git=has_git_executable(),
    )

    results: list[CheckResult] = []
    for rule in ALL_RULES:
        if rule.rule_id in normalized_ignore:
            continue
        if preset not in rule.applies_to:
            continue
        results.extend(rule.run(context))

    results.sort(key=_sort_key)
    paper_hint = (
        preset_source == "auto" and preset == "minimal" and has_paper_like_signals(resolved_root)
    )
    return CheckReport(
        root=resolved_root,
        results=results,
        preset=preset,
        preset_source=preset_source,
        strict=opts.strict,
        paper_hint=paper_hint,
    )
