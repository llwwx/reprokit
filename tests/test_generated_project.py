"""End-to-end execution tests for generated minimal and paper projects.

Runs real ``python -m <pkg>.main`` and ``pytest`` subprocesses on generated
repositories across preset and optional-module flag combinations.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from reprokit.cli import app

runner = CliRunner()


def _subproc_env(project_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    src_path = str((project_dir / "src").resolve())
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = f"{src_path}{os.pathsep}{existing}" if existing else src_path
    return env


def _run_python(project_dir: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=str(project_dir),
        env=_subproc_env(project_dir),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def _generate(tmp_path: Path, dirname: str, extra_flags: list[str]) -> Path:
    target = tmp_path / dirname
    res = runner.invoke(app, ["init", str(target), "--no-git", "--yes", *extra_flags])
    assert res.exit_code == 0, f"reprokit init failed:\n{res.stdout}"
    return target


@pytest.mark.parametrize(
    ("dirname", "flags", "expect_tests"),
    [
        ("min-default", ["--preset", "minimal"], True),
        ("min-dl", ["--preset", "minimal", "--dl"], True),
        ("min-no-config", ["--preset", "minimal", "--no-config"], True),
        ("min-no-logging", ["--preset", "minimal", "--no-logging"], True),
        ("min-no-tests", ["--preset", "minimal", "--no-tests"], False),
        (
            "min-bare",
            ["--preset", "minimal", "--no-config", "--no-logging", "--no-dl", "--no-tests"],
            False,
        ),
    ],
)
def test_generated_minimal_combinations_run_and_pass_pytest(
    tmp_path: Path,
    dirname: str,
    flags: list[str],
    expect_tests: bool,
) -> None:
    project_dir = _generate(tmp_path, dirname, flags)
    pkg = dirname.replace("-", "_")

    main_res = _run_python(project_dir, ["-m", f"{pkg}.main"])
    assert main_res.returncode == 0, (
        f"main failed:\nSTDOUT:{main_res.stdout}\nSTDERR:{main_res.stderr}"
    )

    if expect_tests:
        pytest_res = _run_python(project_dir, ["-m", "pytest"])
        assert pytest_res.returncode == 0, (
            f"generated pytest failed:\nSTDOUT:{pytest_res.stdout}\nSTDERR:{pytest_res.stderr}"
        )
    else:
        assert not (project_dir / "tests").exists()


@pytest.mark.parametrize(
    ("dirname", "flags", "expect_tests", "expect_dl"),
    [
        ("paper-default", ["--preset", "paper"], True, True),
        ("paper-no-config", ["--preset", "paper", "--no-config"], True, True),
        ("paper-no-logging", ["--preset", "paper", "--no-logging"], True, True),
        ("paper-no-dl", ["--preset", "paper", "--no-dl"], True, False),
        ("paper-no-tests", ["--preset", "paper", "--no-tests"], False, True),
        (
            "paper-bare",
            ["--preset", "paper", "--no-config", "--no-logging", "--no-dl", "--no-tests"],
            False,
            False,
        ),
    ],
)
def test_generated_paper_combinations_run_and_pass_pytest(
    tmp_path: Path,
    dirname: str,
    flags: list[str],
    expect_tests: bool,
    expect_dl: bool,
) -> None:
    project_dir = _generate(tmp_path, dirname, flags)
    pkg = dirname.replace("-", "_")
    out_dir = project_dir / "outputs" / "smoke"

    # Run train mode
    train_res = _run_python(
        project_dir,
        ["-m", f"{pkg}.main", "--mode", "train", "--output-dir", str(out_dir)],
    )
    assert train_res.returncode == 0, (
        f"train failed:\nSTDOUT:{train_res.stdout}\nSTDERR:{train_res.stderr}"
    )
    if expect_dl:
        assert (out_dir / "checkpoint_last.json").is_file()
        assert (out_dir / "checkpoint_last.meta.json").is_file()
    else:
        assert not (project_dir / "src" / pkg / "checkpoint.py").exists()

    # Run eval mode and verify machine-readable eval.json schema
    eval_res = _run_python(
        project_dir,
        ["-m", f"{pkg}.main", "--mode", "eval", "--output-dir", str(out_dir)],
    )
    assert eval_res.returncode == 0, (
        f"eval failed:\nSTDOUT:{eval_res.stdout}\nSTDERR:{eval_res.stderr}"
    )
    eval_json = out_dir / "eval.json"
    assert eval_json.is_file()
    record = json.loads(eval_json.read_text(encoding="utf-8"))
    for key in (
        "experiment",
        "split",
        "metrics",
        "seed",
        "config_path",
        "git_commit",
        "timestamp_utc",
    ):
        assert key in record

    if expect_tests:
        pytest_res = _run_python(project_dir, ["-m", "pytest"])
        assert pytest_res.returncode == 0, (
            f"generated pytest failed:\nSTDOUT:{pytest_res.stdout}\nSTDERR:{pytest_res.stderr}"
        )
    else:
        assert not (project_dir / "tests").exists()


@pytest.mark.skipif(shutil.which("git") is None, reason="git executable not available")
def test_generated_paper_git_commit_clean_and_dirty(tmp_path: Path) -> None:
    project_dir = _generate(tmp_path, "paper-git", ["--preset", "paper"])
    subprocess.run(["git", "init"], cwd=str(project_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(project_dir), check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=str(project_dir), check=True
    )
    subprocess.run(["git", "add", "."], cwd=str(project_dir), check=True)
    subprocess.run(
        ["git", "commit", "-m", "init"], cwd=str(project_dir), check=True, capture_output=True
    )

    # Clean repo -> commit hash without -dirty
    clean_res = _run_python(
        project_dir,
        ["-c", "from paper_git.eval_io import get_git_commit; print(get_git_commit())"],
    )
    assert clean_res.returncode == 0
    clean_commit = clean_res.stdout.strip()
    assert clean_commit != "unknown"
    assert not clean_commit.endswith("-dirty")

    # Dirty repo -> commit hash with -dirty
    (project_dir / "README.md").write_text("modified\n", encoding="utf-8")
    dirty_res = _run_python(
        project_dir,
        ["-c", "from paper_git.checkpoint import get_git_commit; print(get_git_commit())"],
    )
    assert dirty_res.returncode == 0
    dirty_commit = dirty_res.stdout.strip()
    assert dirty_commit == f"{clean_commit}-dirty"


@pytest.mark.skipif(shutil.which("git") is None, reason="git executable not available")
def test_generated_paper_gitignore_allows_placeholders_and_ignores_artifacts(
    tmp_path: Path,
) -> None:
    project_dir = _generate(tmp_path, "paper-ignore", ["--preset", "paper"])
    subprocess.run(["git", "init"], cwd=str(project_dir), check=True, capture_output=True)

    # Create ignored artifacts inside data/, checkpoints/, outputs/, and root
    (project_dir / "checkpoints" / "model.pt").write_bytes(b"fake-weights")
    (project_dir / "data" / "train.parquet").write_bytes(b"fake-parquet")
    (project_dir / "outputs" / "run1").mkdir(parents=True, exist_ok=True)
    (project_dir / "outputs" / "run1" / "log.txt").write_text("run log\n", encoding="utf-8")
    (project_dir / "weights.safetensors").write_bytes(b"fake-safetensors")

    status = subprocess.run(
        ["git", "status", "--porcelain", "-uall"],
        cwd=str(project_dir),
        capture_output=True,
        text=True,
        check=True,
    )
    tracked_candidates = {line[3:].strip() for line in status.stdout.splitlines() if line.strip()}

    # Documentation and placeholder files must remain trackable by git.
    assert "data/README.md" in tracked_candidates
    assert "checkpoints/README.md" in tracked_candidates
    assert "outputs/.gitkeep" in tracked_candidates
    assert ".github/ISSUE_TEMPLATE/bug_report.md" in tracked_candidates
    assert ".github/ISSUE_TEMPLATE/reproduction.md" in tracked_candidates

    # Large artifacts and run outputs must be ignored by git.
    assert "checkpoints/model.pt" not in tracked_candidates
    assert "data/train.parquet" not in tracked_candidates
    assert "outputs/run1/log.txt" not in tracked_candidates
    assert "weights.safetensors" not in tracked_candidates

    ignored_check = subprocess.run(
        [
            "git",
            "check-ignore",
            "checkpoints/model.pt",
            "data/train.parquet",
            "outputs/run1/log.txt",
            "weights.safetensors",
        ],
        cwd=str(project_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert ignored_check.returncode == 0
    ignored_lines = set(ignored_check.stdout.splitlines())
    assert {
        "checkpoints/model.pt",
        "data/train.parquet",
        "outputs/run1/log.txt",
        "weights.safetensors",
    }.issubset(ignored_lines)
