"""Mocked unit tests for interactive prompts and clean abort behavior."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from rich.console import Console
from typer.testing import CliRunner

from reprokit.cli import app
from reprokit.core import prompts

runner = CliRunner()


class _FakePrompt:
    def __init__(self, result: Any = None, exc: BaseException | None = None) -> None:
        self._result = result
        self._exc = exc

    def ask(self) -> Any:
        if self._exc is not None:
            raise self._exc
        return self._result


def test_explicit_cli_options_skip_redundant_prompts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[str] = []

    def _forbid(kind: str) -> Any:
        def _inner(*args: Any, **kwargs: Any) -> Any:
            called.append(kind)
            raise AssertionError(f"Unexpected questionary.{kind} call for pre-supplied option")

        return _inner

    monkeypatch.setattr(prompts.questionary, "select", _forbid("select"))
    monkeypatch.setattr(prompts.questionary, "text", _forbid("text"))
    monkeypatch.setattr(prompts.questionary, "checkbox", _forbid("checkbox"))
    monkeypatch.setattr(
        prompts.questionary,
        "confirm",
        lambda *args, **kwargs: _FakePrompt(result=True),
    )

    inputs = prompts.InitInputs(
        target_dir=tmp_path / "explicit-proj",
        name="Explicit Proj",
        package="explicit_proj",
        preset="minimal",
        description="Already provided",
        author="Alice",
        email="alice@example.com",
        license_id="MIT",
        python_version="3.11",
        use_logging=True,
        use_config=True,
        use_tests=True,
        use_dl=False,
        init_git=False,
    )
    context, target_dir = prompts.collect_interactive(inputs, Console(quiet=True))

    assert called == []
    assert context.project_name == "Explicit Proj"
    assert context.package_name == "explicit_proj"
    assert context.python_version == "3.11"
    assert target_dir == tmp_path / "explicit-proj"


def test_partial_cli_options_only_prompt_missing_fields(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked_texts: list[str] = []
    checkbox_choices: list[str] = []

    def _fake_text(message: str, **kwargs: Any) -> _FakePrompt:
        asked_texts.append(message)
        return _FakePrompt(result=kwargs.get("default", "value"))

    def _fake_select(message: str, **kwargs: Any) -> _FakePrompt:
        asked_texts.append(message)
        return _FakePrompt(result=kwargs.get("default", "MIT"))

    def _fake_checkbox(message: str, choices: list[Any], **kwargs: Any) -> _FakePrompt:
        checkbox_choices.extend(c.value for c in choices)
        return _FakePrompt(result=[c.value for c in choices if c.checked])

    monkeypatch.setattr(prompts.questionary, "text", _fake_text)
    monkeypatch.setattr(prompts.questionary, "select", _fake_select)
    monkeypatch.setattr(prompts.questionary, "checkbox", _fake_checkbox)
    monkeypatch.setattr(
        prompts.questionary,
        "confirm",
        lambda *args, **kwargs: _FakePrompt(result=True),
    )

    inputs = prompts.InitInputs(
        target_dir=tmp_path / "partial-proj",
        preset="minimal",
        name="Partial Proj",
        use_logging=False,
        init_git=False,
    )
    context, _ = prompts.collect_interactive(inputs, Console(quiet=True))

    # Preset and project name were supplied, so they must not be prompted.
    assert not any("Select repository preset" in msg for msg in asked_texts)
    assert not any("Project name:" in msg for msg in asked_texts)
    # Supplied module flags must not appear in checkbox choices.
    assert "logging" not in checkbox_choices
    assert "git" not in checkbox_choices
    assert {"config", "tests", "dl"} == set(checkbox_choices)
    assert context.use_logging is False
    assert context.init_git is False


@pytest.mark.parametrize(
    "abort_prompt",
    [
        _FakePrompt(result=None),
        _FakePrompt(exc=KeyboardInterrupt()),
    ],
)
def test_interactive_abort_exits_cleanly_without_creating_target_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    abort_prompt: _FakePrompt,
) -> None:
    target = tmp_path / "should-not-exist"
    monkeypatch.setattr(
        prompts.questionary,
        "select",
        lambda *args, **kwargs: abort_prompt,
    )

    result = runner.invoke(app, ["init", str(target)])
    assert result.exit_code != 0
    assert "cancelled" in result.stdout.lower()
    assert not target.exists()


def test_interactive_decline_confirmation_leaves_no_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "declined-proj"
    monkeypatch.setattr(
        prompts.questionary,
        "confirm",
        lambda *args, **kwargs: _FakePrompt(result=False),
    )

    result = runner.invoke(
        app,
        [
            "init",
            str(target),
            "--preset",
            "minimal",
            "--name",
            "Declined",
            "--package",
            "declined",
            "--description",
            "desc",
            "--author",
            "Alice",
            "--email",
            "a@b.com",
            "--license",
            "MIT",
            "--python-version",
            "3.10",
            "--logging",
            "--config",
            "--tests",
            "--no-dl",
            "--no-git",
        ],
    )
    assert result.exit_code != 0
    assert "cancelled" in result.stdout.lower()
    assert not target.exists()
