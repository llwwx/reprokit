"""Unit and integration tests for RK1xx-RK6xx static checker rules and anti-false-positive guards."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from reprokit.checker import CheckOptions, run_checks


def _make_clean_minimal_repo(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text(
        "# Demo\n\n## Installation\n\n```bash\npip install -e .\n```\n\n"
        "## Quick Start\n\n```bash\npython -m demo.main\n```\n",
        encoding="utf-8",
    )
    (root / "LICENSE").write_text("MIT License\nCopyright 2026\n", encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n*.py[cod]\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    (root / "src" / "demo").mkdir(parents=True, exist_ok=True)
    (root / "src" / "demo" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    return root


def _make_clean_paper_repo(root: Path) -> Path:
    _make_clean_minimal_repo(root)
    (root / "README.md").write_text(
        "# Paper Title\n\n"
        "## Installation\n\n```bash\npip install -e .\n```\n\n"
        "## Data Preparation\n\nSee data/README.md.\n\n"
        "## Quick Start\n\n```bash\npython -m demo.main\n```\n\n"
        "## Reproducing Paper Results\n\n"
        "| Paper Table | Config | Script | Expected Result |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| Table 1 | configs/exp.yaml | scripts/run.sh | 84.2 |\n\n"
        "## Citation\n\n```bibtex\n@inproceedings{demo2026, title={Demo}}\n```\n",
        encoding="utf-8",
    )
    (root / "REPRODUCE.md").write_text("# Reproduce\n\nRun scripts/run.sh.\n", encoding="utf-8")
    (root / "MODEL_CARD.md").write_text("# Model Card\n\nDetails.\n", encoding="utf-8")
    (root / "CITATION.cff").write_text(
        "cff-version: 1.2.0\ntitle: Demo Paper\nauthors:\n  - name: Alice\n",
        encoding="utf-8",
    )
    (root / ".gitignore").write_text(
        "__pycache__/\n*.py[cod]\ndata/*\n!data/README.md\n"
        "checkpoints/*\n!checkpoints/README.md\noutputs/*\n!outputs/.gitkeep\n",
        encoding="utf-8",
    )
    (root / "configs" / "experiments").mkdir(parents=True, exist_ok=True)
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "scripts" / "run.sh").write_bytes(b"#!/usr/bin/env bash\necho ok\n")
    return root


def test_rk1xx_missing_core_files_and_auto_preset(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    report = run_checks(empty)
    ids = {r.rule_id for r in report.results}
    assert report.preset == "minimal"
    assert {"RK101", "RK102", "RK103", "RK104"}.issubset(ids)
    assert not report.passed

    paper_missing = tmp_path / "paper_missing"
    _make_clean_minimal_repo(paper_missing)
    (paper_missing / "MODEL_CARD.md").write_text("# Card\n", encoding="utf-8")
    paper_report = run_checks(paper_missing)
    assert paper_report.preset == "paper"
    paper_ids = {r.rule_id for r in paper_report.results}
    assert "RK105" in paper_ids  # missing REPRODUCE.md (ERROR)
    assert "RK106" in paper_ids  # missing CITATION.cff (WARN)
    assert "RK108" in paper_ids  # missing configs/ and scripts/ (WARN)
    assert not paper_report.passed


def test_rk2xx_strips_fenced_code_blocks_before_heading_and_table_detection(tmp_path: Path) -> None:
    repo = _make_clean_paper_repo(tmp_path / "readme_fences")
    # Put "# Installation" and "# Quick Start" and a fake table ONLY inside fenced code blocks!
    (repo / "README.md").write_text(
        "# Paper Title\n\n"
        "```bash\n"
        "# Installation\n"
        "pip install foo\n"
        "# Quick Start\n"
        "# Data Preparation\n"
        "| Paper Table | Config | Script |\n"
        "| :--- | :--- | :--- |\n"
        "| Table 1 | a | b |\n"
        "```\n\n"
        "~~~\n"
        "# Citation\n"
        "~~~\n",
        encoding="utf-8",
    )
    report = run_checks(repo, CheckOptions(preset="paper"))
    ids = {r.rule_id for r in report.results}
    assert {"RK201", "RK202", "RK203", "RK204", "RK205"}.issubset(ids)


def test_rk202_accepts_reproduction_section_with_commands_and_rejects_prose_only(
    tmp_path: Path,
) -> None:
    repo = _make_clean_minimal_repo(tmp_path / "repro_heading")
    (repo / "README.md").write_text(
        "# Demo\n\n## Installation\n\n```bash\npip install -e .\n```\n\n"
        "## Reproduction\n\n```bash\npython scripts/run.py\n```\n",
        encoding="utf-8",
    )
    ok_report = run_checks(repo, CheckOptions(strict=True))
    assert not any(r.rule_id == "RK202" for r in ok_report.results)

    # Reproduction heading with prose only (no command code block) still triggers RK202.
    (repo / "README.md").write_text(
        "# Demo\n\n## Installation\n\n```bash\npip install -e .\n```\n\n"
        "## Reproduction\n\nCode instructions coming soon.\n",
        encoding="utf-8",
    )
    warn_report = run_checks(repo)
    assert any(r.rule_id == "RK202" for r in warn_report.results)


def test_rk206_detects_hardcoded_paths_in_doc_command_blocks_and_skips_text_blocks(
    tmp_path: Path,
) -> None:
    repo = _make_clean_minimal_repo(tmp_path / "doc_cmd_paths")
    readme_text = "\n".join(
        [
            "# Demo",
            "",
            "## Installation",
            "",
            "```bash",
            "pip install -e .",
            "```",
            "",
            "## Quick Start",
            "",
            "```text",
            "Target: " + "D" + ":\\A0-reserch\\demo",
            "PY=" + "/home" + "/researcher/.venv/bin/python",
            "```",
            "",
            "```json",
            '{"root": "' + "C" + ':\\\\Users\\\\dev\\\\repo"}',
            "```",
            "",
            "```bash",
            "# Ignored example line",
            "PY=" + "/home" + "/researcher/venv/bin/python",
            "OK=" + "/home" + "/researcher/ignored/python  # reprokit: ignore RK206",
            "```",
        ]
    )
    (repo / "README.md").write_text(readme_text + "\n", encoding="utf-8")

    report = run_checks(repo)
    rk206 = [r for r in report.results if r.rule_id == "RK206"]
    assert len(rk206) == 1
    assert rk206[0].severity == "warning"
    assert rk206[0].path is not None and rk206[0].path.name == "README.md"
    assert rk206[0].line == 22


def test_rk301_detects_hardcoded_paths_and_respects_uris_comments_tests_and_ignore(
    tmp_path: Path,
) -> None:
    repo = _make_clean_minimal_repo(tmp_path / "paths_repo")

    # Safe file with URIs, comments, /tmp/, /usr/bin/env, and explicit inline ignore
    safe_code = "\n".join(
        [
            "#!/usr/bin/env python3",
            "# Comment with " + "/home" + "/alice/secret should be skipped",
            'GCS = "gs://my-bucket/data/train.parquet"',
            'HF = "hf://datasets/org/repo/file.json"',
            'S3 = "s3://bucket/checkpoints/model.pt"',
            'FTP = "ftp://mirror.example.org/pub/file.tar"',
            'WANDB = "wandb://team/project/run123"',
            'HTTP = "https://example.com/Users/alice/page"',
            'FILE_URI = "file:///C:/Users/alice/index.html"',
            'TMP_DIR = "/tmp/cache"',
            'REGEX_LIT = re.sub(r"' + "D" + r':\\[^\s<>）\]]+", "", xml)',
            'IGNORED_WIN = "' + "D" + ":\\\\local\\\\data" + '"  # reprokit: ignore',
            'IGNORED_UNIX = "' + "/home" + "/bob/data" + '"  # reprokit: ignore RK301',
        ]
    )
    (repo / "src" / "demo" / "safe.py").write_text(safe_code + "\n", encoding="utf-8")

    # Tests directory must be skipped by RK301
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_paths.py").write_text(
        'SAMPLE = "' + "C" + ":\\\\Users\\\\dev\\\\data" + '"\n',
        encoding="utf-8",
    )

    clean_report = run_checks(repo, CheckOptions(strict=True))
    assert clean_report.passed, clean_report.results

    # Now introduce real hardcoded Unix and Windows paths
    bad_unix = 'DATA = "' + "/home" + "/researcher/imagenet/train" + '"\n'
    bad_win = 'WEIGHTS = "' + "D" + ":/experiments/run1/model.pt" + '"\n'
    (repo / "src" / "demo" / "bad.py").write_text(bad_unix + bad_win, encoding="utf-8")

    bad_report = run_checks(repo)
    rk301_hits = [r for r in bad_report.results if r.rule_id == "RK301"]
    assert len(rk301_hits) == 2
    assert {r.line for r in rk301_hits} == {1, 2}
    assert not bad_report.passed


def test_rk301_skips_oversized_text_files_and_scans_notebook_code_cells_only(
    tmp_path: Path,
) -> None:
    repo = _make_clean_minimal_repo(tmp_path / "nb_repo")

    # Notebook with bad path ONLY in outputs (must NOT trigger) and URI in code cell (must NOT trigger)
    nb_safe = {
        "cells": [
            {
                "cell_type": "markdown",
                "source": ["See " + "/Users" + "/alice/notes\n"],
            },
            {
                "cell_type": "code",
                "source": ['uri = "gs://bucket/data"\n'],
                "outputs": [
                    {"output_type": "stream", "text": ["Loaded " + "/home" + "/alice/data\n"]}
                ],
            },
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    (repo / "notebooks").mkdir()
    (repo / "notebooks" / "safe.ipynb").write_text(json.dumps(nb_safe), encoding="utf-8")

    # Oversized >2MB python file should be skipped by RK301
    oversized = "# pad\n" * 400_000 + 'BAD = "' + "/home" + '/alice/big"\n'
    assert len(oversized.encode("utf-8")) > 2 * 1024 * 1024
    (repo / "src" / "demo" / "huge.py").write_text(oversized, encoding="utf-8")

    report = run_checks(repo, CheckOptions(max_file_mb=50.0))
    assert not any(r.rule_id == "RK301" for r in report.results)

    # Notebook with real hardcoded path in a code cell MUST trigger RK301
    nb_bad = {
        "cells": [
            {
                "cell_type": "code",
                "source": ['path = "' + "/Users" + '/alice/dataset"\n'],
                "outputs": [],
            }
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    (repo / "notebooks" / "bad.ipynb").write_text(json.dumps(nb_bad), encoding="utf-8")
    bad_report = run_checks(repo, CheckOptions(max_file_mb=50.0))
    rk301_nb = [r for r in bad_report.results if r.rule_id == "RK301"]
    assert len(rk301_nb) == 1
    assert rk301_nb[0].path is not None and rk301_nb[0].path.name == "bad.ipynb"


def test_rk302_pickle_in_checkpoint_and_rk303_crlf(tmp_path: Path) -> None:
    repo = _make_clean_paper_repo(tmp_path / "smells")
    (repo / "src" / "demo" / "checkpoint.py").write_text(
        "import pickle\ndef save(obj, fh):\n    pickle.dump(obj, fh)\n",
        encoding="utf-8",
    )
    (repo / "scripts" / "train.sh").write_bytes(b"#!/usr/bin/env bash\r\necho hi\r\n")

    report = run_checks(repo, CheckOptions(preset="paper"))
    ids = {r.rule_id for r in report.results}
    assert "RK302" in ids
    assert "RK303" in ids


@pytest.mark.skipif(shutil.which("git") is None, reason="git executable not available")
def test_rk401_and_rk402_git_accelerated_checks(tmp_path: Path) -> None:
    repo = _make_clean_paper_repo(tmp_path / "git_hygiene")
    subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)

    # Ignored weight inside checkpoints/ must NOT trigger RK401 or RK402
    (repo / "checkpoints").mkdir(exist_ok=True)
    (repo / "checkpoints" / "ignored.pt").write_bytes(b"ignored-weight")

    # Untracked, unignored weight at root MUST trigger RK402 (WARN)
    (repo / "stray_model.pt").write_bytes(b"stray-weight")

    # Tracked weight MUST trigger RK401 (ERROR)
    (repo / "tracked_model.onnx").write_bytes(b"tracked-weight")
    subprocess.run(["git", "add", "tracked_model.onnx"], cwd=str(repo), check=True)

    report = run_checks(repo, CheckOptions(preset="paper"))
    rk401 = [r for r in report.results if r.rule_id == "RK401"]
    rk402 = [r for r in report.results if r.rule_id == "RK402"]
    assert (
        len(rk401) == 1 and rk401[0].path is not None and rk401[0].path.name == "tracked_model.onnx"
    )
    assert len(rk402) == 1 and rk402[0].path is not None and rk402[0].path.name == "stray_model.pt"
    assert not report.passed


def test_rk5xx_whole_word_tbd_and_excludes_issue_templates(tmp_path: Path) -> None:
    repo = _make_clean_paper_repo(tmp_path / "release_docs")
    # Issue template containing TBD and checkboxes MUST NOT trigger RK502
    issue_dir = repo / ".github" / "ISSUE_TEMPLATE"
    issue_dir.mkdir(parents=True)
    (issue_dir / "reproduction.md").write_text("- [ ] TBD item\n", encoding="utf-8")
    # Substring like "ATBDX" inside README must NOT trigger whole-word \bTBD\b
    readme = repo / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\nIdentifier ATBDX is fine.\n", encoding="utf-8"
    )

    clean_report = run_checks(repo, CheckOptions(preset="paper", strict=True))
    assert clean_report.passed, clean_report.results

    # Whole-word TBD in REPRODUCE.md triggers RK502 (WARN)
    (repo / "REPRODUCE.md").write_text("# Reproduce\n\nGPU: TBD\n", encoding="utf-8")
    warn_report = run_checks(repo, CheckOptions(preset="paper"))
    assert warn_report.passed  # RK502 is WARN, never ERROR
    assert any(r.rule_id == "RK502" for r in warn_report.results)


def test_rk6xx_eval_json_contract_and_bounded_depth(tmp_path: Path) -> None:
    repo = _make_clean_paper_repo(tmp_path / "eval_repo")
    # Valid clean eval.json
    valid_path = repo / "outputs" / "table1" / "eval.json"
    valid_path.parent.mkdir(parents=True, exist_ok=True)
    valid_record = {
        "experiment": "table1_main",
        "split": "test",
        "metrics": {"acc": 0.91},
        "seed": 42,
        "config_path": "configs/experiments/table1_main.yaml",
        "git_commit": "a1b2c3d",
        "timestamp_utc": "2026-01-01T00:00:00+00:00",
    }
    valid_path.write_text(json.dumps(valid_record), encoding="utf-8")
    ok_report = run_checks(repo, CheckOptions(preset="paper", strict=True))
    assert ok_report.passed, ok_report.results
    assert not any(r.rule_id in {"RK601", "RK602"} for r in ok_report.results)

    # Dirty git_commit triggers RK602 (INFO)
    dirty_record = dict(valid_record, git_commit="a1b2c3d-dirty")
    valid_path.write_text(json.dumps(dirty_record), encoding="utf-8")
    dirty_report = run_checks(repo, CheckOptions(preset="paper", strict=True))
    assert dirty_report.passed  # INFO does not fail even under --strict
    assert any(r.rule_id == "RK602" for r in dirty_report.results)

    # Deeply nested (>4 levels) invalid eval.json should be skipped by bounded discovery
    deep_bad = repo / "outputs" / "a" / "b" / "c" / "d" / "e" / "eval.json"
    deep_bad.parent.mkdir(parents=True, exist_ok=True)
    deep_bad.write_text('{"incomplete": true}', encoding="utf-8")
    bounded_report = run_checks(repo, CheckOptions(preset="paper"))
    assert not any(r.rule_id == "RK601" for r in bounded_report.results)

    # Missing required field within bounded depth triggers RK601 (ERROR)
    bad_path = repo / "outputs" / "bad" / "eval.json"
    bad_path.parent.mkdir(parents=True, exist_ok=True)
    bad_path.write_text(json.dumps({"experiment": "broken"}), encoding="utf-8")
    err_report = run_checks(repo, CheckOptions(preset="paper"))
    assert not err_report.passed
    assert any(r.rule_id == "RK601" for r in err_report.results)
