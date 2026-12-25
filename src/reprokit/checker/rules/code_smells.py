"""RK3xx: Static code & configuration smell detection with strict anti-false-positive guards."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from reprokit.checker.collector import PRUNED_DIR_NAMES, read_text_safely
from reprokit.checker.models import CheckContext, CheckPreset, CheckResult

ALL_PRESETS: tuple[CheckPreset, ...] = ("minimal", "paper")
PAPER_ONLY: tuple[CheckPreset, ...] = ("paper",)

MAX_TEXT_FILE_BYTES = 2 * 1024 * 1024
MAX_NOTEBOOK_FILE_BYTES = 5 * 1024 * 1024

CODE_EXTENSIONS: frozenset[str] = frozenset({".py", ".sh", ".yaml", ".yml", ".toml"})
SCAN_SUBDIRS: tuple[str, ...] = ("src", "scripts", "configs")
EXCLUDED_DIRS: frozenset[str] = PRUNED_DIR_NAMES | frozenset({"tests", "docs"})

# Strip URI schemes (https://, gs://, hf://, s3://, ftp://, wandb://, file://, etc.)
# before checking for local filesystem paths.
_URI_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s\"'<>()]+")

# Unix home/root/WSL local absolute paths followed by a valid path-name start char.
_UNIX_ABS_RE = re.compile(
    r"(?<![A-Za-z0-9_./:-])/(?:(?:home|Users)/[A-Za-z0-9_.-]+|root|mnt/[a-z])/(?=[A-Za-z0-9_.\-\u4e00-\u9fff])"
)

# Windows drive paths with strict leading boundary, excluding `://` URIs and regex character classes.
_WIN_ABS_RE = re.compile(
    r"(?<![A-Za-z0-9_])[A-Za-z]:(?:\\{1,2}|/(?!/))(?=[A-Za-z0-9_.\-\u4e00-\u9fff])"
)

_IGNORE_MARKER = "reprokit: ignore"
_PICKLE_RE = re.compile(r"\bpickle\.(?:load|loads|dump|dumps)\s*\(")


def _has_ignore_marker(line: str, rule_id: str) -> bool:
    idx = line.find("#")
    if idx == -1:
        return False
    comment = line[idx:].lower()
    if _IGNORE_MARKER not in comment:
        return False
    # Allow either blanket `# reprokit: ignore` or rule-specific `# reprokit: ignore RK301`
    tail = comment.split(_IGNORE_MARKER, 1)[1].strip()
    if not tail:
        return True
    tokens = re.findall(r"rk\d+", tail)
    if not tokens:
        return True
    return rule_id.lower() in tokens


def _is_comment_line(line: str) -> bool:
    return line.lstrip().startswith("#")


def _strip_inline_comment(line: str) -> str:
    """Remove trailing `# ...` comments when not inside quotes (lightweight heuristic)."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            return line[:idx]
    return line


def find_hardcoded_path(line: str, *, rule_id: str = "RK301") -> str | None:
    """Return the matched local absolute path prefix in ``line``, or ``None``."""
    if _is_comment_line(line) or _has_ignore_marker(line, rule_id):
        return None
    code_part = _strip_inline_comment(line)
    if not code_part.strip():
        return None
    sanitized = _URI_RE.sub("", code_part)

    win_match = _WIN_ABS_RE.search(sanitized)
    if win_match:
        return win_match.group(0)
    unix_match = _UNIX_ABS_RE.search(sanitized)
    if unix_match:
        return unix_match.group(0)
    return None


def _line_has_hardcoded_path(line: str) -> str | None:
    return find_hardcoded_path(line, rule_id="RK301")


def _is_binary_file(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            chunk = fh.read(8192)
        return b"\x00" in chunk
    except OSError:
        return True


def _iter_scannable_code_files(root: Path) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()

    # 1. Root-level code/config files
    try:
        for entry in sorted(root.iterdir(), key=lambda p: p.name):
            if entry.is_file() and entry.suffix.lower() in CODE_EXTENSIONS:
                resolved = entry.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    files.append(entry)
    except OSError:
        pass

    # 2. src/, scripts/, configs/ subtrees
    for subdir in SCAN_SUBDIRS:
        base = root / subdir
        if not base.is_dir():
            continue
        for current, dirnames, filenames in os.walk(base, onerror=lambda _err: None):
            dirnames[:] = sorted(
                d for d in dirnames if d not in EXCLUDED_DIRS and not d.endswith(".egg-info")
            )
            cur_path = Path(current)
            for fname in sorted(filenames):
                fpath = cur_path / fname
                if fpath.suffix.lower() not in CODE_EXTENSIONS:
                    continue
                resolved = fpath.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    files.append(fpath)
    return files


def _iter_scannable_notebooks(root: Path) -> list[Path]:
    notebooks: list[Path] = []
    seen: set[Path] = set()
    search_dirs = [root]
    nb_dir = root / "notebooks"
    if nb_dir.is_dir():
        search_dirs.append(nb_dir)

    for folder in search_dirs:
        try:
            for entry in sorted(folder.iterdir(), key=lambda p: p.name):
                if entry.is_file() and entry.suffix.lower() == ".ipynb":
                    resolved = entry.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        notebooks.append(entry)
        except OSError:
            continue
    return notebooks


class RK301HardcodedAbsolutePaths:
    rule_id = "RK301"
    description = (
        "Disallow machine-specific hardcoded absolute paths in code, configs, and scripts."
    )
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        results: list[CheckResult] = []

        for fpath in _iter_scannable_code_files(context.root):
            try:
                if fpath.stat().st_size > MAX_TEXT_FILE_BYTES:
                    continue
            except OSError:
                continue
            if _is_binary_file(fpath):
                continue

            text = read_text_safely(fpath)
            if text is None:
                continue
            lines = text.splitlines()

            for lineno, line in enumerate(lines, start=1):
                matched = _line_has_hardcoded_path(line)
                if matched is not None:
                    results.append(
                        CheckResult(
                            rule_id=self.rule_id,
                            severity="error",
                            message=f"Hardcoded local absolute path detected ({matched!r}).",
                            path=fpath,
                            line=lineno,
                            hint="Read paths from environment variables (e.g. DATA_DIR), CLI flags, or relative configs.",
                        )
                    )

        for nb_path in _iter_scannable_notebooks(context.root):
            try:
                if nb_path.stat().st_size > MAX_NOTEBOOK_FILE_BYTES:
                    continue
            except OSError:
                continue
            nb_text = read_text_safely(nb_path)
            if nb_text is None:
                continue
            try:
                notebook = json.loads(nb_text)
            except (json.JSONDecodeError, TypeError, ValueError):
                continue

            if not isinstance(notebook, dict):
                continue
            cells = notebook.get("cells")
            if not isinstance(cells, list):
                continue

            for cell_idx, cell in enumerate(cells, start=1):
                if not isinstance(cell, dict) or cell.get("cell_type") != "code":
                    continue
                source = cell.get("source", [])
                if isinstance(source, str):
                    src_lines = source.splitlines()
                elif isinstance(source, list):
                    src_lines = [str(item) for item in source]
                else:
                    continue

                for src_line in src_lines:
                    matched = _line_has_hardcoded_path(src_line)
                    if matched is not None:
                        results.append(
                            CheckResult(
                                rule_id=self.rule_id,
                                severity="error",
                                message=(
                                    f"Hardcoded local absolute path in notebook code cell #{cell_idx} "
                                    f"({matched!r})."
                                ),
                                path=nb_path,
                                line=cell_idx,
                                hint="Use relative paths or environment variables instead of machine-specific paths.",
                            )
                        )
                        break

        return results


class RK302PickleCheckpoints:
    rule_id = "RK302"
    description = "Avoid raw pickle serialization inside checkpoint modules."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        results: list[CheckResult] = []
        for fpath in _iter_scannable_code_files(context.root):
            if fpath.suffix.lower() != ".py":
                continue
            lower_name = fpath.name.lower()
            if "checkpoint" not in lower_name and "ckpt" not in lower_name:
                continue
            try:
                if fpath.stat().st_size > MAX_TEXT_FILE_BYTES:
                    continue
            except OSError:
                continue
            text = read_text_safely(fpath)
            if text is None:
                continue
            lines = text.splitlines()

            for lineno, line in enumerate(lines, start=1):
                if _is_comment_line(line) or _has_ignore_marker(line, self.rule_id):
                    continue
                code_part = _strip_inline_comment(line)
                if _PICKLE_RE.search(code_part):
                    results.append(
                        CheckResult(
                            rule_id=self.rule_id,
                            severity="warning",
                            message="Direct pickle usage detected inside checkpoint module.",
                            path=fpath,
                            line=lineno,
                            hint="Prefer JSON / safetensors / torch.save with a human-readable .meta.json sidecar.",
                        )
                    )
        return results


class RK303ShellScriptLineEndings:
    rule_id = "RK303"
    description = "Shell scripts under scripts/ should use LF line endings."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        scripts_dir = context.root / "scripts"
        if not scripts_dir.is_dir():
            return []
        results: list[CheckResult] = []
        for sh_file in sorted(scripts_dir.rglob("*.sh")):
            if not sh_file.is_file():
                continue
            try:
                raw = sh_file.read_bytes()
            except OSError:
                continue
            if b"\r\n" in raw:
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="info",
                        message="Shell script contains Windows CRLF line endings.",
                        path=sh_file,
                        hint="Convert to LF line endings so the script executes cleanly on Linux/WSL/macOS.",
                    )
                )
        return results


CODE_SMELL_RULES = (
    RK301HardcodedAbsolutePaths(),
    RK302PickleCheckpoints(),
    RK303ShellScriptLineEndings(),
)
