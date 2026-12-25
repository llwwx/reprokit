"""Stress tests for dirty repositories, legacy encodings, corrupt files, and Windows pipes."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from reprokit.checker import CheckOptions, run_checks


def _scaffold_dirty_base(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text(
        "# Dirty Repo\n\n## Installation\n\n```bash\npip install -e .\n```\n\n"
        "## Quick Start\n\n```bash\npython -m dirty.main\n```\n",
        encoding="utf-8",
    )
    (root / "LICENSE").write_text("MIT License\nCopyright 2026\n", encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n*.py[cod]\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname = 'dirty'\n", encoding="utf-8")
    (root / "src" / "dirty").mkdir(parents=True, exist_ok=True)
    return root


def test_gbk_encoded_python_file_triggers_rk301_without_crashing(tmp_path: Path) -> None:
    repo = _scaffold_dirty_base(tmp_path / "gbk_repo")
    gbk_source = (
        "\n".join(
            [
                "# 中文 GBK 注释：历史实验脚本",
                'DATA_DIR = "' + "D" + ':\\\\实验数据\\\\imagenet"',
                'LABEL = "训练集"',
            ]
        )
        + "\n"
    )
    (repo / "src" / "dirty" / "legacy_gbk.py").write_bytes(gbk_source.encode("gbk"))

    # Also drop a non-UTF-8 / Latin-1 byte soup file to ensure fallback never crashes.
    (repo / "src" / "dirty" / "latin1_mess.py").write_bytes(b"x = '\xe9\xe8\xff'\n")

    report = run_checks(repo)
    rk301 = [r for r in report.results if r.rule_id == "RK301"]
    assert len(rk301) == 1
    assert rk301[0].path is not None and rk301[0].path.name == "legacy_gbk.py"
    assert rk301[0].line == 2


def test_corrupt_ipynb_and_corrupt_eval_json_handled_gracefully(tmp_path: Path) -> None:
    repo = _scaffold_dirty_base(tmp_path / "corrupt_repo")
    (repo / "notebooks").mkdir()
    (repo / "notebooks" / "broken.ipynb").write_text("{not valid json!!!", encoding="utf-8")
    (repo / "bad_root.ipynb").write_bytes(b"\xff\xfe\x00\x01corrupt")

    # Corrupted non-UTF-8 eval.json must be reported as RK601 ERROR rather than crashing.
    eval_path = repo / "outputs" / "run1" / "eval.json"
    eval_path.parent.mkdir(parents=True, exist_ok=True)
    eval_path.write_bytes(b"\xff\xfe{invalid")

    report = run_checks(repo)
    assert not report.passed
    rk601 = [r for r in report.results if r.rule_id == "RK601"]
    assert len(rk601) == 1
    assert rk601[0].path == eval_path.resolve()


@pytest.mark.skipif(shutil.which("git") is None, reason="git executable not available")
def test_chinese_filenames_in_git_repo_and_subprocess_pipe_encodings(tmp_path: Path) -> None:
    repo = _scaffold_dirty_base(tmp_path / "中文实验仓库")
    (repo / "src" / "dirty" / "数据加载.py").write_text(
        'NAME = "中文模块"\n',
        encoding="utf-8",
    )
    subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=str(repo), check=True, capture_output=True)

    # Also add an unignored Chinese-named .pt artifact so output includes Chinese path in diagnostics.
    (repo / "模型权重.pt").write_bytes(b"fake-weight")

    report = run_checks(repo)
    rk402 = [r for r in report.results if r.rule_id == "RK402"]
    assert len(rk402) == 1
    assert rk402[0].path is not None and rk402[0].path.name == "模型权重.pt"

    # Real subprocess piped stdout under non-UTF-8 Windows-like encodings (cp1252 and gbk).
    for io_enc in ("cp1252", "gbk"):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = io_enc
        env.pop("PYTHONUTF8", None)

        text_proc = subprocess.run(
            [sys.executable, "-m", "reprokit.cli", "check", str(repo), "--format", "text"],
            env=env,
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert text_proc.returncode == 0, text_proc.stderr.decode("utf-8", errors="replace")
        assert b"UnicodeEncodeError" not in text_proc.stderr

        json_proc = subprocess.run(
            [sys.executable, "-m", "reprokit.cli", "check", str(repo), "--format", "json"],
            env=env,
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert json_proc.returncode == 0, json_proc.stderr.decode("utf-8", errors="replace")
        assert b"UnicodeEncodeError" not in json_proc.stderr
        parsed = json.loads(json_proc.stdout.decode("utf-8"))
        assert parsed["summary"]["error"] == 0
        assert parsed["summary"]["warning"] == 1
        assert parsed["results"][0]["path"] == "模型权重.pt"


def test_permission_error_during_file_read_does_not_crash(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _scaffold_dirty_base(tmp_path / "perm_repo")
    target_py = repo / "src" / "dirty" / "secret.py"
    target_py.write_text("x = 1\n", encoding="utf-8")

    orig_read_bytes = Path.read_bytes

    def _flaky_read_bytes(self: Path) -> bytes:
        if self.resolve() == target_py.resolve():
            raise PermissionError("simulated access denied")
        return orig_read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", _flaky_read_bytes)

    report = run_checks(repo, CheckOptions(strict=True))
    assert report.passed, report.results
