"""RK6xx: Machine-readable ``eval.json`` schema and provenance checks."""

from __future__ import annotations

from reprokit.checker.evaluations import REQUIRED_EVAL_FIELDS as REQUIRED_EVAL_FIELDS
from reprokit.checker.models import CheckContext, CheckPreset, CheckResult

ALL_PRESETS: tuple[CheckPreset, ...] = ("minimal", "paper")


class RK601EvalJsonContract:
    rule_id = "RK601"
    description = "Validate evaluation schema and requested metrics."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        if not context.evaluations and (
            context.options.require_eval or context.options.required_metrics
        ):
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="error",
                    message="No evaluation file found.",
                    hint="Write eval.json under outputs/ (up to four levels deep) or pass --eval-json PATH.",
                )
            ]
        return [
            CheckResult(
                rule_id=self.rule_id,
                severity="error",
                message=item.error,
                path=item.path,
                hint=item.hint,
            )
            for item in context.evaluations
            if item.error is not None
        ]


class RK602EvalJsonGitProvenance:
    rule_id = "RK602"
    description = "Inform when eval.json records an unknown or dirty git_commit."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        results: list[CheckResult] = []
        for item in context.evaluations:
            commit = item.git_commit
            if commit is not None and (commit == "unknown" or commit.endswith("-dirty")):
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="info",
                        message=f"eval.json git_commit is '{commit}' (not from a clean git commit).",
                        path=item.path,
                        hint="Re-run final paper evaluation from a clean committed git state for stronger provenance.",
                    )
                )
        return results


EVAL_CONTRACT_RULES = (
    RK601EvalJsonContract(),
    RK602EvalJsonGitProvenance(),
)
