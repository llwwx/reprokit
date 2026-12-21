"""Tests for template rendering, LF preservation, TBD license, and --template-dir overlay."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from reprokit.core.context import ProjectContext
from reprokit.core.renderer import (
    TargetDirectoryNotEmptyError,
    TemplateDirNotFoundError,
    render_project,
)


def test_render_minimal_project_files_and_lf(tmp_path: Path) -> None:
    ctx = ProjectContext.create(project_name="Demo Minimal", preset="minimal", init_git=False)
    target = tmp_path / "demo-minimal"
    result = render_project(ctx, target)

    assert (target / "pyproject.toml").is_file()
    assert (target / "README.md").is_file()
    assert (target / "LICENSE").is_file()
    assert (target / ".gitignore").is_file()
    assert (target / "configs" / "default.yaml").is_file()
    assert (target / "src" / "demo_minimal" / "main.py").is_file()
    assert (target / "src" / "demo_minimal" / "config.py").is_file()
    assert (target / "src" / "demo_minimal" / "logger.py").is_file()
    assert not (target / "src" / "demo_minimal" / "checkpoint.py").exists()
    assert not (target / "REPRODUCE.md").exists()
    assert result.overridden_files == []

    # Shell script must use LF only (no CRLF).
    run_sh = (target / "scripts" / "run.sh").read_bytes()
    assert b"\r\n" not in run_sh
    assert b"-m demo_minimal.main" in run_sh


def test_render_paper_project_full_structure_and_lf(tmp_path: Path) -> None:
    ctx = ProjectContext.create(
        project_name="Vision Paper",
        preset="paper",
        paper_title="Scalable Reproducible Vision",
        venue="NeurIPS 2026",
        init_git=False,
    )
    target = tmp_path / "vision-paper"
    render_project(ctx, target)

    expected_paths = [
        "README.md",
        "REPRODUCE.md",
        "MODEL_CARD.md",
        "CITATION.cff",
        "LICENSE",
        ".gitignore",
        "pyproject.toml",
        ".github/ISSUE_TEMPLATE/bug_report.md",
        ".github/ISSUE_TEMPLATE/reproduction.md",
        "configs/default.yaml",
        "configs/model/default.yaml",
        "configs/data/default.yaml",
        "configs/train/default.yaml",
        "configs/experiments/table1_main.yaml",
        "scripts/train.sh",
        "scripts/eval.sh",
        "scripts/reproduce_table1.sh",
        "data/README.md",
        "checkpoints/README.md",
        "outputs/.gitkeep",
        "docs/.gitkeep",
        "assets/.gitkeep",
        "src/vision_paper/__init__.py",
        "src/vision_paper/main.py",
        "src/vision_paper/eval_io.py",
        "src/vision_paper/config.py",
        "src/vision_paper/logger.py",
        "src/vision_paper/seed.py",
        "src/vision_paper/checkpoint.py",
        "tests/test_smoke.py",
        "tests/test_config.py",
        "tests/test_logger.py",
        "tests/test_dl.py",
        "tests/test_eval_io.py",
    ]
    for rel in expected_paths:
        assert (target / rel).is_file(), f"Missing generated file: {rel}"
    assert not (target / "github").exists()

    for sh_rel in ("scripts/train.sh", "scripts/eval.sh", "scripts/reproduce_table1.sh"):
        raw = (target / sh_rel).read_bytes()
        assert b"\r\n" not in raw
        assert b"-m vision_paper.main" in raw
        assert b'PYTHON_BIN="${PYTHON_BIN:-python}"' in raw

    readme = (target / "README.md").read_text(encoding="utf-8")
    assert "Scalable Reproducible Vision" in readme
    assert "NeurIPS 2026" in readme
    assert "Pre-Release Verification Checklist" in readme


def test_license_tbd_omits_spdx_from_pyproject_and_writes_placeholder(tmp_path: Path) -> None:
    ctx = ProjectContext.create(
        project_name="Lab Secret",
        preset="paper",
        license_id="TBD",
        init_git=False,
    )
    target = tmp_path / "lab-secret"
    render_project(ctx, target)

    pyproject_text = (target / "pyproject.toml").read_text(encoding="utf-8")
    assert "license =" not in pyproject_text
    if sys.version_info >= (3, 11):
        import tomllib

        pyproject = tomllib.loads(pyproject_text)
        assert "license" not in pyproject["project"]

    license_text = (target / "LICENSE").read_text(encoding="utf-8")
    assert "TBD" in license_text
    assert "All rights reserved" in license_text

    cff_text = (target / "CITATION.cff").read_text(encoding="utf-8")
    assert 'license: "TBD"' not in cff_text


def test_template_dir_overlay_by_target_output_path(tmp_path: Path) -> None:
    custom_dir = tmp_path / "custom_templates"
    (custom_dir / "configs").mkdir(parents=True)
    (custom_dir / "README.md.j2").write_text(
        "# Custom README for {{ project_name }} ({{ package_name }})\n",
        encoding="utf-8",
    )
    (custom_dir / "configs" / "default.yaml.j2").write_text(
        "experiment: custom_{{ package_name }}\nseed: 999\n",
        encoding="utf-8",
    )
    (custom_dir / "LICENSE").write_text("STATIC CUSTOM LICENSE\n", encoding="utf-8")

    ctx = ProjectContext.create(project_name="Overlay App", preset="minimal", init_git=False)
    target = tmp_path / "overlay-app"
    result = render_project(ctx, target, template_dir=custom_dir)

    assert set(result.overridden_files) == {"README.md", "configs/default.yaml", "LICENSE"}
    assert (target / "README.md").read_text(encoding="utf-8") == (
        "# Custom README for Overlay App (overlay_app)\n"
    )
    assert "seed: 999" in (target / "configs" / "default.yaml").read_text(encoding="utf-8")
    assert (target / "LICENSE").read_text(encoding="utf-8") == "STATIC CUSTOM LICENSE\n"
    # Non-overridden files still fall back to built-in templates.
    assert (target / "src" / "overlay_app" / "main.py").is_file()


def test_non_empty_dir_protection_and_force_override(tmp_path: Path) -> None:
    target = tmp_path / "existing"
    target.mkdir()
    (target / "keep.txt").write_text("hello", encoding="utf-8")

    ctx = ProjectContext.create(project_name="Existing", preset="minimal", init_git=False)
    with pytest.raises(TargetDirectoryNotEmptyError):
        render_project(ctx, target, force=False)

    render_project(ctx, target, force=True)
    assert (target / "keep.txt").is_file()
    assert (target / "pyproject.toml").is_file()


def test_missing_template_dir_raises(tmp_path: Path) -> None:
    ctx = ProjectContext.create(project_name="Missing Tpl", preset="minimal", init_git=False)
    with pytest.raises(TemplateDirNotFoundError):
        render_project(ctx, tmp_path / "out", template_dir=tmp_path / "does_not_exist")


def test_shell_scripts_marked_executable_on_posix(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chmod_calls: list[tuple[Path, int]] = []

    monkeypatch.setattr("reprokit.core.renderer._is_posix", lambda: True)
    monkeypatch.setattr(
        "reprokit.core.renderer.os.chmod",
        lambda path, mode: chmod_calls.append((Path(path), mode)),
    )

    ctx = ProjectContext.create(project_name="Posix Scripts", preset="paper", init_git=False)
    target = tmp_path / "posix-scripts"
    render_project(ctx, target)

    chmod_rel = {
        path.relative_to(target).as_posix(): mode for path, mode in chmod_calls
    }
    assert chmod_rel == {
        "scripts/train.sh": 0o755,
        "scripts/eval.sh": 0o755,
        "scripts/reproduce_table1.sh": 0o755,
    }


def test_force_refuses_outside_target_symlink(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    victim = outside / "default.yaml"
    victim.write_text("preserve me", encoding="utf-8")
    try:
        (target / "configs").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlink creation unavailable")
    ctx = ProjectContext.create(project_name="Existing", preset="minimal", init_git=False)
    with pytest.raises(ValueError, match="escapes target directory"):
        render_project(ctx, target, force=True)
    assert victim.read_text(encoding="utf-8") == "preserve me"
    assert list(target.iterdir()) == [target / "configs"]
