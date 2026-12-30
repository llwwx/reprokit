"""Parse each evaluation once, retaining only findings for RK601 and RK602."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REQUIRED_EVAL_FIELDS: tuple[str, ...] = (
    "experiment",
    "split",
    "metrics",
    "seed",
    "config_path",
    "git_commit",
    "timestamp_utc",
)


@dataclass(frozen=True)
class Evaluation:
    path: Path
    git_commit: str | None = None
    error: str | None = None
    hint: str | None = None


def _finite_number(token: str) -> float:
    number = float(token)
    if not math.isfinite(number):
        raise ValueError(f"non-finite number {token!r}")
    return number


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for name, value in pairs:
        if name in obj:
            raise ValueError(f"duplicate key {name!r}")
        obj[name] = value
    return obj


def _metric_error(metrics: dict[str, Any], required: tuple[str, ...]) -> str | None:
    missing = [repr(name) for name in required if name not in metrics]
    # bool inherits int in Python, but a JSON boolean cannot stand in for a score.
    invalid = [
        repr(name)
        for name in required
        if name in metrics and type(metrics[name]) not in (int, float)
    ]
    issues = []
    if missing:
        issues.append(f"Missing required metric(s): {', '.join(missing)}.")
    if invalid:
        issues.append(f"Expected finite numeric metric(s): {', '.join(invalid)}.")
    return " ".join(issues) or None


def inspect_evaluation(path: Path, required: tuple[str, ...]) -> Evaluation:
    """Check a UTF-8 evaluation object without coercing strings or booleans."""
    try:
        data = json.loads(
            path.read_text(encoding="utf-8"),
            parse_constant=_finite_number,
            parse_float=_finite_number,
            object_pairs_hook=_unique_object,
        )
        if not isinstance(data, dict):
            raise ValueError("Top-level eval.json value must be a JSON object.")
    except (OSError, ValueError, RecursionError) as exc:
        return Evaluation(
            path,
            error=f"Invalid eval.json: {exc}",
            hint="Write machine-readable JSON using eval_io.write_eval_json().",
        )

    commit = data.get("git_commit")
    if not isinstance(commit, str):
        commit = None
    missing = [field for field in REQUIRED_EVAL_FIELDS if field not in data]
    if missing:
        return Evaluation(
            path,
            commit,
            f"eval.json is missing required field(s): {', '.join(missing)}.",
            f"Record all required fields: {', '.join(REQUIRED_EVAL_FIELDS)}.",
        )
    if not isinstance(data["metrics"], dict):
        return Evaluation(
            path,
            commit,
            "eval.json field 'metrics' must be a JSON object.",
            "Store named numeric metrics as a JSON object under 'metrics'.",
        )
    error = _metric_error(data["metrics"], required)
    if error:
        return Evaluation(
            path,
            commit,
            error,
            "Write each required key directly under 'metrics' with a finite JSON number.",
        )
    return Evaluation(path, commit)
