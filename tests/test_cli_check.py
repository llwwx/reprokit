"""CLI, end-to-end init->check contract, and dogfooding tests for ``reprokit check``."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from reprokit import __version__
from reprokit.checker import CheckReport, CheckResult
from reprokit.cli import app

runner = CliRunner()
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def test_checker_dataclasses_constructible(tmp_path: Path) -> None:
    item = CheckResult(
        rule_id="RK001",
        severity="warning",
        message="Placeholder diagnostic",
        path=tmp_path / "README.md",
    )
    report = CheckReport(root=tmp_path, results=[item])
    assert report.root == tmp_path
    assert len(report.results) == 1


@pytest.mark.parametrize(
    ("dirname", "init_flags"),
    [
        ("min-default", ["--preset", "minimal"]),
        ("min-dl", ["--preset", "minimal", "--dl"]),
        ("min-no-config", ["--preset", "minimal", "--no-config"]),
        ("min-no-logging", ["--preset", "minimal", "--no-logging"]),
        ("min-no-tests", ["--preset", "minimal", "--no-tests"]),
        ("min-tbd", ["--preset", "minimal", "--license", "TBD"]),
        (
            "min-bare",
            ["--preset", "minimal", "--no-config", "--no-logging", "--no-dl", "--no-tests"],
        ),
        ("paper-default", ["--preset", "paper"]),
        ("paper-no-config", ["--preset", "paper", "--no-config"]),
        ("paper-no-logging", ["--preset", "paper", "--no-logging"]),
        ("paper-no-dl", ["--preset", "paper", "--no-dl"]),
        ("paper-no-tests", ["--preset", "paper", "--no-tests"]),
        ("paper-tbd", ["--preset", "paper", "--license", "TBD"]),
        (
            "paper-bare",
            ["--preset", "paper", "--no-config", "--no-logging", "--no-dl", "--no-tests"],
        ),
    ],
)
def test_init_to_check_always_zero_errors(
    tmp_path: Path,
    dirname: str,
    init_flags: list[str],
) -> None:
    target = tmp_path / dirname
    init_res = runner.invoke(app, ["init", str(target), "--no-git", "--yes", *init_flags])
    assert init_res.exit_code == 0, init_res.stdout

    check_res = runner.invoke(app, ["check", str(target), "--format", "json"])
    assert check_res.exit_code == 0, check_res.stdout
    assert not _ANSI_RE.search(check_res.stdout)

    payload = json.loads(check_res.stdout)
    assert payload["version"] == __version__
    assert payload["passed"] is True
    assert payload["summary"]["error"] == 0


def test_init_paper_strict_fails_before_cleanup_and_passes_after_cleanup(tmp_path: Path) -> None:
    target = tmp_path / "my-paper"
    init_res = runner.invoke(
        app,
        [
            "init",
            str(target),
            "--preset",
            "paper",
            "--paper-title",
            "Clean Reproducible Paper",
            "--venue",
            "ICML 2026",
            "--repo-url",
            "https://github.com/org/my-paper",
            "--license",
            "MIT",
            "--no-git",
            "--yes",
        ],
    )
    assert init_res.exit_code == 0, init_res.stdout

    # Fresh paper project has RK502 warnings (TBD / unchecked checklist) -> fails under --strict
    strict_before = runner.invoke(app, ["check", str(target), "--strict", "--format", "json"])
    assert strict_before.exit_code == 1
    before_data = json.loads(strict_before.stdout)
    assert before_data["summary"]["error"] == 0
    assert before_data["summary"]["warning"] >= 1
    assert any(item["rule_id"] == "RK502" for item in before_data["results"])

    # Ignoring RK502 makes --strict pass
    strict_ignored = runner.invoke(
        app,
        ["check", str(target), "--strict", "--ignore", "RK502", "--format", "json"],
    )
    assert strict_ignored.exit_code == 0, strict_ignored.stdout

    # Completing checklists and replacing TBD tokens makes --strict pass with 0 errors and 0 warnings
    for rel in (
        "README.md",
        "REPRODUCE.md",
        "MODEL_CARD.md",
        "checkpoints/README.md",
        "data/README.md",
    ):
        doc = target.joinpath(*rel.split("/"))
        text = doc.read_text(encoding="utf-8")
        text = text.replace("- [ ]", "- [x]").replace("TBD", "v1.0-verified")
        doc.write_text(text, encoding="utf-8")

    # Add a clean eval.json as well
    eval_path = target / "outputs" / "table1" / "eval.json"
    eval_path.parent.mkdir(parents=True, exist_ok=True)
    eval_path.write_text(
        json.dumps(
            {
                "experiment": "table1_main",
                "split": "test",
                "metrics": {"accuracy": 0.92},
                "seed": 42,
                "config_path": "configs/experiments/table1_main.yaml",
                "git_commit": "abcdef1",
                "timestamp_utc": "2026-01-01T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )

    strict_after = runner.invoke(app, ["check", str(target), "--strict", "--format", "json"])
    assert strict_after.exit_code == 0, strict_after.stdout
    after_data = json.loads(strict_after.stdout)
    assert after_data["summary"]["error"] == 0
    assert after_data["summary"]["warning"] == 0
    assert after_data["passed"] is True


def test_check_cli_invalid_options_exit_code_2(tmp_path: Path) -> None:
    missing_dir = runner.invoke(app, ["check", str(tmp_path / "nonexistent")])
    assert missing_dir.exit_code == 2

    bad_preset = runner.invoke(app, ["check", str(tmp_path), "--preset", "unknown"])
    assert bad_preset.exit_code == 2

    bad_format = runner.invoke(app, ["check", str(tmp_path), "--format", "xml"])
    assert bad_format.exit_code == 2

    bad_rule = runner.invoke(app, ["check", str(tmp_path), "--ignore", "RK999"])
    assert bad_rule.exit_code == 2

    bad_mb = runner.invoke(app, ["check", str(tmp_path), "--max-file-mb", "0"])
    assert bad_mb.exit_code == 2


def test_check_text_output_renders_cleanly(tmp_path: Path) -> None:
    target = tmp_path / "text-demo"
    runner.invoke(app, ["init", str(target), "--preset", "minimal", "--no-git", "--yes"])
    res = runner.invoke(app, ["check", str(target)])
    assert res.exit_code == 0
    assert "reprokit check" in res.stdout
    assert "PASS" in res.stdout


def test_dogfood_reprokit_repository_passes_strict_check() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    res = runner.invoke(app, ["check", str(repo_root), "--strict", "--format", "json"])
    assert res.exit_code == 0, res.stdout
    data = json.loads(res.stdout)
    assert data["passed"] is True
    assert data["summary"]["error"] == 0
    assert data["summary"]["warning"] == 0


def test_text_output_collapses_more_than_5_matches_and_verbose_expands(tmp_path: Path) -> None:
    target = tmp_path / "many-hits"
    runner.invoke(app, ["init", str(target), "--preset", "minimal", "--no-git", "--yes"])

    long_sub = (
        target / "src" / "many_hits" / "very_long_nested_module_directory_for_truncation_test"
    )
    long_sub.mkdir(parents=True, exist_ok=True)
    bad_file = long_sub / "hardcoded_paths_example.py"
    lines = [f'PATH_{i} = "' + "/mnt" + f'/d/research/dataset_{i}"' for i in range(1, 9)]
    bad_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    default_res = runner.invoke(app, ["check", str(target)])
    assert default_res.exit_code == 1
    assert "(8 matches)" in default_res.stdout
    assert "... and 3 more (use --verbose or --format json to see all)" in default_res.stdout
    # Full path + line number must not be truncated with ellipsis.
    assert (
        "very_long_nested_module_directory_for_truncation_test/hardcoded_paths_example.py:1"
        in default_res.stdout
    )
    assert "hardcoded_paths_example.py:8" not in default_res.stdout

    verbose_res = runner.invoke(app, ["check", str(target), "--verbose"])
    assert verbose_res.exit_code == 1
    assert "... and 3 more" not in verbose_res.stdout
    assert "hardcoded_paths_example.py:8" in verbose_res.stdout


def test_auto_mode_displays_paper_tip_for_paper_like_minimal_repo(tmp_path: Path) -> None:
    target = tmp_path / "paper-like"
    runner.invoke(app, ["init", str(target), "--preset", "minimal", "--no-git", "--yes"])
    (target / "paper").mkdir()

    auto_res = runner.invoke(app, ["check", str(target)])
    assert auto_res.exit_code == 0
    assert "minimal (auto)" in auto_res.stdout
    assert "--preset paper" in auto_res.stdout

    explicit_res = runner.invoke(app, ["check", str(target), "--preset", "minimal"])
    assert explicit_res.exit_code == 0
    assert "Paper-like structure detected" not in explicit_res.stdout
