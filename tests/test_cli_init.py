"""CLI tests for ``reprokit init`` and ``reprokit --version``."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from reprokit import __version__
from reprokit.cli import app

runner = CliRunner()


def test_version_flag() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_init_yes_without_target_or_name_fails() -> None:
    result = runner.invoke(app, ["init", "--yes"])
    assert result.exit_code != 0
    normalized = " ".join(result.stdout.split())
    assert "TARGET_DIR or --name" in normalized


def test_init_minimal_non_interactive(tmp_path: Path) -> None:
    target = tmp_path / "my-minimal"
    result = runner.invoke(
        app,
        [
            "init",
            str(target),
            "--preset",
            "minimal",
            "--author",
            "Alice",
            "--license",
            "Apache-2.0",
            "--no-git",
            "--yes",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert (target / "pyproject.toml").is_file()
    assert (target / "src" / "my_minimal" / "main.py").is_file()
    assert not (target / ".git").exists()
    assert "Apache-2.0" in (target / "LICENSE").read_text(encoding="utf-8")


def test_init_paper_non_interactive_with_custom_template(tmp_path: Path) -> None:
    tpl_dir = tmp_path / "tpl"
    tpl_dir.mkdir()
    (tpl_dir / "README.md.j2").write_text("# Custom {{ paper_title }}\n", encoding="utf-8")

    target = tmp_path / "my-paper"
    result = runner.invoke(
        app,
        [
            "init",
            str(target),
            "--preset",
            "paper",
            "--paper-title",
            "Fast Reproducible Diffusion",
            "--venue",
            "ICML 2026",
            "--license",
            "TBD",
            "--template-dir",
            str(tpl_dir),
            "--no-git",
            "--yes",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert (target / "README.md").read_text(
        encoding="utf-8"
    ) == "# Custom Fast Reproducible Diffusion\n"
    assert (target / "REPRODUCE.md").is_file()
    assert (target / "MODEL_CARD.md").is_file()
    assert (target / "CITATION.cff").is_file()


def test_init_non_empty_dir_requires_force(tmp_path: Path) -> None:
    target = tmp_path / "occupied"
    target.mkdir()
    (target / "file.txt").write_text("existing", encoding="utf-8")

    fail_res = runner.invoke(app, ["init", str(target), "--no-git", "--yes"])
    assert fail_res.exit_code != 0
    assert "--force" in fail_res.stdout

    ok_res = runner.invoke(app, ["init", str(target), "--no-git", "--yes", "--force"])
    assert ok_res.exit_code == 0, ok_res.stdout


def test_init_invalid_preset_exits_nonzero(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["init", str(tmp_path / "bad"), "--preset", "invalid", "--no-git", "--yes"],
    )
    assert result.exit_code != 0
    assert "Unsupported preset" in result.stdout
