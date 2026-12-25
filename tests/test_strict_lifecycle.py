"""Exercise strict checks and their JSON exit contract on the minimal preset."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from reprokit.checker import CheckOptions, run_checks
from reprokit.cli import app


@pytest.mark.parametrize("replacement", [None, b"", b" \n\t"])
def test_license_is_required_even_for_a_minimal_scaffold(
    tmp_path: Path, replacement: bytes | None
) -> None:
    root = tmp_path / "my-exp"
    runner = CliRunner()
    init = runner.invoke(app, ["init", str(root), "--preset", "minimal", "--yes", "--no-git"])
    assert init.exit_code == 0, init.output
    args = ["check", str(root), "--strict", "--format", "json"]
    success = runner.invoke(app, args)
    assert success.exit_code == 0, success.output
    baseline = json.loads(success.stdout)
    assert baseline["passed"] and baseline["preset"] == "minimal"
    assert baseline["summary"] == {"error": 0, "warning": 0, "info": 0}

    path = root / "LICENSE"
    saved = path.read_bytes()
    if replacement is not None:
        path.write_bytes(replacement)
    else:
        path.unlink()
    failure = runner.invoke(app, args)
    assert failure.exit_code == 1, failure.output
    data = json.loads(failure.stdout)
    assert data["strict"] and not data["passed"]
    assert data["summary"] == {"error": 1, "warning": 0, "info": 0}
    (finding,) = data["results"]
    assert finding["rule_id"] == "RK102" and finding["path"] == "LICENSE"
    assert not run_checks(root, CheckOptions(strict=True)).passed

    path.write_bytes(saved)
    restored = runner.invoke(app, args)
    assert restored.exit_code == 0 and json.loads(restored.stdout) == baseline
