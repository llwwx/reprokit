"""Repository discovery, git-accelerated file listing, and bounded scanners."""

from __future__ import annotations

import fnmatch
import os
import shutil
import subprocess
from collections import deque
from pathlib import Path

from reprokit.checker.models import CheckPreset

PRUNED_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        "node_modules",
        "build",
        "dist",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".eggs",
        ".tox",
        ".nox",
    }
)

PAPER_SIGNAL_FILES: tuple[str, ...] = (
    "REPRODUCE.md",
    "MODEL_CARD.md",
    "CITATION.cff",
)

PAPER_HINT_DIRS: tuple[str, ...] = ("paper", "figures", "results")


def detect_preset(root: Path) -> CheckPreset:
    """Heuristically detect whether ``root`` is a ``paper`` or ``minimal`` repository."""
    for name in PAPER_SIGNAL_FILES:
        if find_root_file(root, (name,)) is not None:
            return "paper"
    if (root / "configs" / "experiments").is_dir():
        return "paper"
    return "minimal"


def has_paper_like_signals(root: Path) -> bool:
    """Return True when a ``minimal``-detected repo looks like an unstandardized paper repo."""
    for dirname in PAPER_HINT_DIRS:
        if (root / dirname).is_dir():
            return True

    readme = find_root_file(root, ("README.md",))
    if readme is None:
        return False
    text = read_text_safely(readme)
    if text is None:
        return False

    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            ch = stripped[0]
            count = len(stripped) - len(stripped.lstrip(ch))
            if not in_fence and count >= 3:
                in_fence = True
                fence_char = ch
                fence_len = count
                continue
            if (
                in_fence
                and ch == fence_char
                and count >= fence_len
                and stripped.strip() == ch * count
            ):
                in_fence = False
                continue
        if in_fence:
            continue
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip().lower()
            if any(kw in heading for kw in ("reproduction", "reproduce", "复现")):
                return True
    return False


def find_root_file(root: Path, candidates: tuple[str, ...]) -> Path | None:
    """Find the first matching file in ``root`` (case-insensitive fallback)."""
    for name in candidates:
        direct = root / name
        if direct.is_file():
            return direct

    lowered = {name.lower(): idx for idx, name in enumerate(candidates)}
    matches: list[tuple[int, Path]] = []
    try:
        for child in root.iterdir():
            if child.is_file() and child.name.lower() in lowered:
                matches.append((lowered[child.name.lower()], child))
    except OSError:
        return None

    if not matches:
        return None
    matches.sort(key=lambda pair: pair[0])
    return matches[0][1]


def has_git_executable() -> bool:
    """Return True if ``git`` is available on PATH."""
    return shutil.which("git") is not None


def is_git_repository(root: Path) -> bool:
    """Return True if ``root`` itself is the root of a git repository or worktree."""
    return (root / ".git").exists()


def read_text_safely(path: Path) -> str | None:
    """Read text with UTF-8 -> gb18030 -> replace fallback; return ``None`` on OSError."""
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    for encoding in ("utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _decode_git_path(raw: bytes) -> str:
    """Decode raw git ``-z`` path bytes safely without producing lone surrogates."""
    for encoding in ("utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _run_git_ls_files(root: Path, args: list[str]) -> list[Path] | None:
    """Run ``git ls-files -z`` and return existing paths under ``root``, or ``None`` on error."""
    try:
        completed = subprocess.run(
            ["git", "-c", "core.quotepath=false", "ls-files", "-z", *args],
            cwd=str(root),
            capture_output=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if completed.returncode != 0:
        return None

    paths: list[Path] = []
    for raw_entry in completed.stdout.split(b"\x00"):
        if not raw_entry:
            continue
        rel = _decode_git_path(raw_entry)
        full = root.joinpath(*rel.split("/"))
        try:
            if full.is_file():
                paths.append(full)
        except OSError:
            continue
    return paths


def git_tracked_files(root: Path) -> list[Path] | None:
    """Return git-tracked files via ``git ls-files -z --cached``."""
    return _run_git_ls_files(root, ["--cached"])


def git_untracked_non_ignored_files(root: Path) -> list[Path] | None:
    """Return untracked, non-ignored files via ``git ls-files -z --others --exclude-standard``."""
    return _run_git_ls_files(root, ["--others", "--exclude-standard"])


def _load_basic_gitignore_patterns(root: Path) -> tuple[list[str], list[str]]:
    """Parse lightweight ignore and negation patterns from ``.gitignore`` for non-git fallback."""
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return [], []
    text = read_text_safely(gitignore)
    if text is None:
        return [], []
    ignores: list[str] = []
    negations: list[str] = []
    lines = text.splitlines()

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("!"):
            negations.append(stripped[1:].lstrip("/"))
        else:
            ignores.append(stripped.lstrip("/"))
    return ignores, negations


def _is_basic_gitignored(rel_posix: str, ignores: list[str], negations: list[str]) -> bool:
    """Best-effort matcher for common ``.gitignore`` rules when git is unavailable."""
    name = rel_posix.rsplit("/", 1)[-1]
    ignored = False
    for pattern in ignores:
        clean = pattern.rstrip("/")
        if "/" in clean:
            if fnmatch.fnmatch(rel_posix, clean) or rel_posix.startswith(f"{clean}/"):
                ignored = True
            elif clean.endswith("/*"):
                prefix = clean[:-1]
                if rel_posix.startswith(prefix):
                    ignored = True
        else:
            if fnmatch.fnmatch(name, clean) or fnmatch.fnmatch(rel_posix, clean):
                ignored = True

    if ignored:
        for pattern in negations:
            clean = pattern.rstrip("/")
            if "/" in clean:
                if fnmatch.fnmatch(rel_posix, clean):
                    return False
            else:
                if fnmatch.fnmatch(name, clean):
                    return False
    return ignored


def walk_pruned_files(
    root: Path,
    *,
    respect_gitignore: bool = True,
    max_files: int = 5000,
) -> list[Path]:
    """Traverse files under ``root`` with aggressive directory pruning and a safety cap."""
    ignores, negations = _load_basic_gitignore_patterns(root) if respect_gitignore else ([], [])
    ignored_top_dirs = {
        pat[:-2] for pat in ignores if pat.endswith("/*") and "/" not in pat[:-2]
    } | {pat.rstrip("/") for pat in ignores if pat.endswith("/") and "/" not in pat.rstrip("/")}

    collected: list[Path] = []
    resolved_root = root.resolve()

    for current, dirnames, filenames in os.walk(resolved_root, onerror=lambda _err: None):
        cur_path = Path(current)
        try:
            rel_dir = cur_path.relative_to(resolved_root)
        except ValueError:
            continue

        rel_dir_posix = "" if str(rel_dir) == "." else rel_dir.as_posix()

        # Prune virtualenv, build, cache, and ignored top-level bulk directories in-place.
        kept_dirs: list[str] = []
        for dirname in sorted(dirnames):
            if dirname in PRUNED_DIR_NAMES or dirname.endswith(".egg-info"):
                continue
            if respect_gitignore and rel_dir_posix == "" and dirname in ignored_top_dirs:
                # Keep scanning only if a negation rule explicitly re-includes a file inside it.
                has_negation = any(neg.startswith(f"{dirname}/") for neg in negations)
                if not has_negation:
                    continue
            elif respect_gitignore and rel_dir_posix in ignored_top_dirs:
                # Never recurse into nested subdirectories of ignored top-level data/outputs dirs.
                continue
            kept_dirs.append(dirname)
        dirnames[:] = kept_dirs

        for filename in sorted(filenames):
            file_path = cur_path / filename
            rel_posix = f"{rel_dir_posix}/{filename}" if rel_dir_posix else filename
            if respect_gitignore and _is_basic_gitignored(rel_posix, ignores, negations):
                continue
            collected.append(file_path)
            if len(collected) >= max_files:
                return collected

    return collected


def find_eval_json_files(
    root: Path,
    extra_paths: tuple[Path, ...] = (),
    *,
    max_depth: int = 4,
) -> list[Path]:
    """Find ``eval.json`` files under ``outputs/`` within ``max_depth`` plus explicit paths."""
    found: list[Path] = []
    seen: set[Path] = set()

    for explicit in extra_paths:
        resolved = explicit.resolve()
        if resolved not in seen:
            seen.add(resolved)
            found.append(resolved)

    outputs_dir = root / "outputs"
    if outputs_dir.is_dir():
        queue: deque[tuple[Path, int]] = deque([(outputs_dir, 0)])
        while queue:
            current_dir, depth = queue.popleft()
            try:
                entries = sorted(current_dir.iterdir(), key=lambda p: p.name)
            except OSError:
                continue
            for entry in entries:
                try:
                    is_file = entry.is_file()
                    is_dir = entry.is_dir()
                except OSError:
                    continue
                if is_file and entry.name == "eval.json":
                    try:
                        resolved = entry.resolve()
                    except OSError:
                        continue
                    if resolved not in seen:
                        seen.add(resolved)
                        found.append(resolved)
                elif is_dir and depth < max_depth and entry.name not in PRUNED_DIR_NAMES:
                    queue.append((entry, depth + 1))

    return found
