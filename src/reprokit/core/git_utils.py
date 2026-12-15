"""Git helper utilities with graceful fallback when git is unavailable."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def _read_git_config(key: str) -> str:
    """Return a git config value or empty string if unavailable."""
    if shutil.which("git") is None:
        return ""
    try:
        completed = subprocess.run(
            ["git", "config", "--get", key],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def get_git_user_info() -> tuple[str, str]:
    """Return ``(user.name, user.email)`` from global git config."""
    return _read_git_config("user.name"), _read_git_config("user.email")


def init_git_repo(target_dir: Path) -> tuple[bool, str]:
    """Initialize a git repository inside ``target_dir``.

    Returns a ``(success, message)`` pair and never raises when git is missing.
    """
    if (target_dir / ".git").exists():
        return True, "Existing git repository detected; skipped git init."

    if shutil.which("git") is None:
        return False, "git executable not found on PATH; skipped git init."

    try:
        completed = subprocess.run(
            ["git", "init"],
            cwd=str(target_dir),
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"git init failed: {exc}"

    if completed.returncode != 0:
        stderr = completed.stderr.strip() or completed.stdout.strip()
        return False, f"git init failed: {stderr}"

    return True, "Initialized empty git repository."
