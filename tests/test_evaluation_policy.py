"""Exercise release requirements through the public CLI and Python API."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from reprokit.checker import CheckOptions, run_checks
from reprokit.checker.evaluations import inspect_evaluation
from reprokit.cli import app

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "evaluation.json"
runner = CliRunner()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    target = tmp_path / "experiment"
    result = runner.invoke(app, ["init", str(target), "--no-git", "--yes", "--preset", "minimal"])
    assert result.exit_code == 0, result.stdout
    return target


def _write(path: Path, **metrics: object) -> None:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data.update(metrics=metrics, git_commit="9dd42a7")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_new_scaffold_only_needs_results_when_requested(repo: Path) -> None:
    assert run_checks(repo, CheckOptions(strict=True)).passed
    for flags in (["--require-eval"], ["--require-metric", "loss"]):
        result = runner.invoke(app, ["check", str(repo), "--format", "json", *flags])
        assert result.exit_code == 1
        report = json.loads(result.stdout)
        assert not report["passed"]
        (finding,) = report["results"]
        assert finding["rule_id"] == "RK601"
        assert finding["path"] is None
        assert "--eval-json" in finding["hint"]


def test_multiple_metrics_apply_to_every_discovered_and_explicit_record(repo: Path) -> None:
    good = repo / "outputs" / "seed0" / "eval.json"
    _write(good, accuracy=0, loss=-0.25)
    bad = repo / "outputs" / "seed1" / "eval.json"
    _write(bad, accuracy=True, Loss=1.2)
    args = [
        "check",
        str(repo),
        "--format",
        "json",
        "--require-metric",
        "accuracy",
        "--require-metric",
        " loss ",
        "--require-metric",
        "loss",
        "--eval-json",
        str(bad),
        "--eval-json",
        str(good),
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    (finding,) = json.loads(result.stdout)["results"]
    assert finding["path"] == "outputs/seed1/eval.json"
    assert finding["message"] == (
        "Missing required metric(s): 'loss'. Expected finite numeric metric(s): 'accuracy'."
    )
    _write(bad, accuracy=1.0, loss=0)
    assert runner.invoke(app, args).exit_code == 0
    # An extra evaluation expands the set of files to check.
    result = runner.invoke(app, [*args, "--eval-json", str(FIXTURE)])
    assert result.exit_code == 1
    assert [i["rule_id"] for i in json.loads(result.stdout)["results"]] == ["RK601", "RK602"]


@pytest.mark.parametrize("value", [True, False, None, "0.85", [], {"mean": 0.8}])
def test_no_metric_coercion_or_implicit_traversal(tmp_path: Path, value: object) -> None:
    path = tmp_path / "eval.json"
    _write(path, **{"val.score": value, "val": {"score": 0.8}})
    assert inspect_evaluation(path, ()).error is None
    error = inspect_evaluation(path, ("val.score",)).error
    assert error and "'val.score'" in error
    _write(path, **{"val.score": 0})
    assert inspect_evaluation(path, ("val.score",)).error is None


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity", "1e999", "-1e999"])
def test_non_finite_values_rejected_even_without_required_names(tmp_path: Path, token: str) -> None:
    path = tmp_path / "eval.json"
    text = FIXTURE.read_text(encoding="utf-8").replace("0.875", token)
    path.write_text(text, encoding="utf-8")
    error = inspect_evaluation(path, ()).error
    assert error and "non-finite" in error


def test_duplicate_keys_and_excess_nesting_are_reported_not_raised(repo: Path) -> None:
    file = repo / "outputs" / "eval.json"
    file.parent.mkdir(exist_ok=True)
    text = FIXTURE.read_text(encoding="utf-8").replace("0.875", '0.8, "accuracy": 0.9')
    for content, expected in [
        (text, "duplicate key"),
        ("[" * 5000 + "]" * 5000, "Invalid eval.json"),
    ]:
        file.write_text(content, encoding="utf-8")
        result = runner.invoke(app, ["check", str(repo), "--format", "json"])
        assert result.exit_code == 1
        (finding,) = json.loads(result.stdout)["results"]
        assert finding["rule_id"] == "RK601"
        assert expected in finding["message"]


def test_single_read_per_run_and_fresh_data_on_second_run(repo: Path) -> None:
    path = repo / "outputs" / "eval.json"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(FIXTURE.read_bytes())
    opts = CheckOptions(eval_json_paths=(path, path), required_metrics=("accuracy",), strict=True)
    with patch("reprokit.checker.models.inspect_evaluation", wraps=inspect_evaluation) as inspect:
        first = run_checks(repo, opts)
        inspect.assert_called_once_with(path.resolve(), ("accuracy",))
        assert first.passed
        assert [i.rule_id for i in first.results] == ["RK602"]
        _write(path, f1=0.9)
        second = run_checks(repo, opts)
        assert not second.passed
        assert [i.rule_id for i in second.results] == ["RK601"]
        assert inspect.call_count == 2


@pytest.mark.parametrize(
    "args",
    [
        ["--require-metric", "  "],
        ["--ignore", "rk601", "--require-eval"],
        ["--ignore", "RK601", "--require-metric", "score"],
        ["--max-file-mb", "nan"],
        ["--max-file-mb", "inf"],
        ["--max-file-mb", "1e308"],
    ],
)
def test_invalid_requirements_are_usage_errors(tmp_path: Path, args: list[str]) -> None:
    assert runner.invoke(app, ["check", str(tmp_path), *args]).exit_code == 2
