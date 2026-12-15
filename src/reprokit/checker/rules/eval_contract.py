"""RK6xx: Machine-readable ``eval.json`` schema and provenance checks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from reprokit.checker.collector import find_eval_json_files
from reprokit.checker.models import CheckContext, CheckPreset, CheckResult

ALL_PRESETS: tuple[CheckPreset, ...] = ("minimal", "paper")

REQUIRED_EVAL_FIELDS: tuple[str, ...] = (
    "experiment",
    "split",
    "metrics",
    "seed",
    "config_path",
    "git_commit",
    "timestamp_utc",
)


def _load_eval_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("utf-8")
        raw = json.loads(text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"Unable to parse JSON: {exc}"
    if not isinstance(raw, dict):
        return None, "Top-level eval.json value must be a JSON object."
    return raw, None


class RK601EvalJsonContract:
    rule_id = "RK601"
    description = "Validate required schema fields in discovered eval.json files."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        eval_files = find_eval_json_files(
            context.root,
            context.options.eval_json_paths,
            max_depth=4,
        )
        results: list[CheckResult] = []
        for path in eval_files:
            data, err = _load_eval_json(path)
            if err is not None or data is None:
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="error",
                        message=f"Invalid eval.json: {err}",
                        path=path,
                        hint="Write machine-readable JSON using eval_io.write_eval_json().",
                    )
                )
                continue

            missing = [field for field in REQUIRED_EVAL_FIELDS if field not in data]
            if missing:
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="error",
                        message=f"eval.json is missing required field(s): {', '.join(missing)}.",
                        path=path,
                        hint="Ensure eval.json records experiment, split, metrics, seed, config_path, git_commit, and timestamp_utc.",
                    )
                )
                continue

            if not isinstance(data["metrics"], dict):
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="error",
                        message="eval.json field 'metrics' must be a JSON object.",
                        path=path,
                        hint="Store named numeric metrics as a JSON object under 'metrics'.",
                    )
                )
        return results


class RK602EvalJsonGitProvenance:
    rule_id = "RK602"
    description = "Inform when eval.json records an unknown or dirty git_commit."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        eval_files = find_eval_json_files(
            context.root,
            context.options.eval_json_paths,
            max_depth=4,
        )
        results: list[CheckResult] = []
        for path in eval_files:
            data, err = _load_eval_json(path)
            if err is not None or data is None:
                continue
            commit = data.get("git_commit")
            if not isinstance(commit, str):
                continue
            if commit == "unknown" or commit.endswith("-dirty"):
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="info",
                        message=f"eval.json git_commit is '{commit}' (not from a clean git commit).",
                        path=path,
                        hint="Re-run final paper evaluation from a clean committed git state for stronger provenance.",
                    )
                )
        return results


EVAL_CONTRACT_RULES = (
    RK601EvalJsonContract(),
    RK602EvalJsonGitProvenance(),
)
