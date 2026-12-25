"""RK2xx: README & REPRODUCE completeness checks with code-fence awareness."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from reprokit.checker.collector import find_root_file, read_text_safely
from reprokit.checker.models import CheckContext, CheckPreset, CheckResult
from reprokit.checker.rules.code_smells import find_hardcoded_path

ALL_PRESETS: tuple[CheckPreset, ...] = ("minimal", "paper")
PAPER_ONLY: tuple[CheckPreset, ...] = ("paper",)

_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")

_INSTALL_KW = ("installation", "install", "setup", "environment", "安装", "环境")
_QUICKSTART_KW = (
    "quick start",
    "quickstart",
    "usage",
    "getting started",
    "running",
    "reproduction",
    "reproduce",
    "快速开始",
    "使用",
    "复现",
    "运行",
)
_DATA_KW = ("data", "dataset", "数据")
_REPRO_KW = ("reproduc", "table", "benchmark", "result", "experiment", "复现", "实验")
_CITATION_KW = ("citation", "cite", "bibtex", "引用")

COMMAND_FENCE_LANGS: frozenset[str] = frozenset(
    {
        "",
        "bash",
        "sh",
        "shell",
        "zsh",
        "console",
        "powershell",
        "ps1",
        "cmd",
        "bat",
    }
)


@dataclass(frozen=True)
class ReadmeSection:
    title: str
    level: int
    raw_lines: list[str]
    prose_lines: list[str]


def strip_fenced_code_blocks(text: str) -> str:
    """Remove lines inside Markdown fenced code blocks (``` or ~~~), preserving line count."""
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in text.splitlines():
        match = _FENCE_RE.match(line)
        if not in_fence:
            if match:
                fence = match.group(1)
                in_fence = True
                fence_char = fence[0]
                fence_len = len(fence)
                out.append("")
            else:
                out.append(line)
        else:
            if match:
                fence = match.group(1)
                rest = match.group(2).strip()
                if fence[0] == fence_char and len(fence) >= fence_len and rest == "":
                    in_fence = False
            out.append("")
    return "\n".join(out)


def iter_command_code_block_lines(text: str) -> Iterator[tuple[int, str]]:
    """Yield ``(1-based lineno, line)`` inside shell/command fenced blocks only."""
    in_fence = False
    is_command_block = False
    fence_char = ""
    fence_len = 0

    for lineno, line in enumerate(text.splitlines(), start=1):
        match = _FENCE_RE.match(line)
        if not in_fence:
            if match:
                fence = match.group(1)
                info = match.group(2).strip()
                lang = info.split()[0].lower() if info else ""
                in_fence = True
                fence_char = fence[0]
                fence_len = len(fence)
                is_command_block = lang in COMMAND_FENCE_LANGS
            continue

        if match:
            fence = match.group(1)
            rest = match.group(2).strip()
            if fence[0] == fence_char and len(fence) >= fence_len and rest == "":
                in_fence = False
                is_command_block = False
                continue

        if is_command_block:
            yield lineno, line


def parse_readme_sections(text: str) -> tuple[list[ReadmeSection], str]:
    """Parse README headings outside fenced code blocks into sections."""
    stripped_text = strip_fenced_code_blocks(text)
    raw_lines = text.splitlines()
    prose_lines = stripped_text.splitlines()

    sections: list[ReadmeSection] = []
    cur_title = ""
    cur_level = 0
    cur_raw: list[str] = []
    cur_prose: list[str] = []

    for raw_line, prose_line in zip(raw_lines, prose_lines):
        heading = _HEADING_RE.match(prose_line)
        if heading:
            if cur_title or cur_raw:
                sections.append(ReadmeSection(cur_title, cur_level, cur_raw, cur_prose))
            cur_level = len(heading.group(1))
            cur_title = heading.group(2).strip()
            cur_raw = []
            cur_prose = []
        else:
            cur_raw.append(raw_line)
            cur_prose.append(prose_line)

    if cur_title or cur_raw:
        sections.append(ReadmeSection(cur_title, cur_level, cur_raw, cur_prose))

    return sections, stripped_text


def _find_matching_indices(
    sections: list[ReadmeSection],
    keywords: tuple[str, ...],
) -> list[int]:
    matched: list[int] = []
    for idx, section in enumerate(sections):
        lower = section.title.lower()
        if any(kw in lower for kw in keywords):
            matched.append(idx)
    return matched


def _section_span_raw_lines(sections: list[ReadmeSection], idx: int) -> list[str]:
    """Return raw lines for ``sections[idx]`` plus its immediately nested subsections."""
    base_level = sections[idx].level
    lines = list(sections[idx].raw_lines)
    for follow in sections[idx + 1 :]:
        if follow.level <= base_level:
            break
        lines.extend(follow.raw_lines)
    return lines


def _has_markdown_table(lines: list[str], require_repro_header: bool) -> bool:
    for idx in range(len(lines) - 1):
        header_line = lines[idx]
        sep_line = lines[idx + 1]
        if "|" in header_line and _TABLE_SEP_RE.match(sep_line):
            if not require_repro_header:
                return True
            lower_hdr = header_line.lower()
            if any(
                token in lower_hdr
                for token in (
                    "table",
                    "config",
                    "script",
                    "metric",
                    "result",
                    "model",
                    "checkpoint",
                    "实验",
                    "配置",
                )
            ):
                return True
    return False


def _load_readme(context: CheckContext) -> tuple[str, list[ReadmeSection], str] | None:
    readme = find_root_file(context.root, ("README.md",))
    if readme is None:
        return None
    text = read_text_safely(readme)
    if text is None or not text.strip():
        return None
    sections, stripped = parse_readme_sections(text)
    return text, sections, stripped


class RK201ReadmeInstall:
    rule_id = "RK201"
    description = "README.md should include an Installation/Setup section with commands."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        loaded = _load_readme(context)
        if loaded is None:
            return []
        _, sections, _ = loaded
        readme = find_root_file(context.root, ("README.md",))
        matched_indices = _find_matching_indices(sections, _INSTALL_KW)
        if not matched_indices:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="README.md is missing an Installation / Environment section.",
                    path=readme,
                    hint="Add an '## Installation' section with Python version and install commands.",
                )
            ]
        has_cmd = any(
            any(
                _FENCE_RE.match(line)
                or any(tok in line.lower() for tok in ("pip ", "uv ", "conda ", "poetry "))
                for line in _section_span_raw_lines(sections, idx)
            )
            for idx in matched_indices
        )
        if not has_cmd:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="README.md Installation section has no code block or install command.",
                    path=readme,
                    hint="Include copy-pasteable install commands (e.g. pip / uv / conda) inside a fenced code block.",
                )
            ]
        return []


class RK202ReadmeQuickStart:
    rule_id = "RK202"
    description = (
        "README.md should include a Quick Start / Usage / Reproduction section with commands."
    )
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        loaded = _load_readme(context)
        if loaded is None:
            return []
        _, sections, _ = loaded
        readme = find_root_file(context.root, ("README.md",))
        matched_indices = _find_matching_indices(sections, _QUICKSTART_KW)
        if not matched_indices:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="README.md is missing a Quick Start / Usage / Reproduction section.",
                    path=readme,
                    hint="Add a '## Quick Start', '## Usage', or '## Reproduction' section with runnable commands.",
                )
            ]

        has_code_block = any(
            any(_FENCE_RE.match(line) for line in _section_span_raw_lines(sections, idx))
            for idx in matched_indices
        )
        if not has_code_block:
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="README.md Quick Start / Reproduction section has no command code block.",
                    path=readme,
                    hint="Add a copy-pasteable fenced code block showing how to run the project.",
                )
            ]
        return []


class RK203ReadmeDataPrep:
    rule_id = "RK203"
    description = "Paper README.md should document data preparation."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        loaded = _load_readme(context)
        if loaded is None:
            return []
        _, sections, _ = loaded
        readme = find_root_file(context.root, ("README.md",))
        if not _find_matching_indices(sections, _DATA_KW):
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="Paper README.md is missing a Data Preparation section.",
                    path=readme,
                    hint="Add a '## Data Preparation' section pointing to data/README.md and $DATA_DIR.",
                )
            ]
        return []


class RK204ReadmeReproTable:
    rule_id = "RK204"
    description = "Paper README.md should map paper tables to configs and scripts."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        loaded = _load_readme(context)
        if loaded is None:
            return []
        _, sections, stripped = loaded
        readme = find_root_file(context.root, ("README.md",))

        repro_indices = _find_matching_indices(sections, _REPRO_KW)
        if any(
            _has_markdown_table(sections[idx].prose_lines, require_repro_header=False)
            for idx in repro_indices
        ):
            return []
        if _has_markdown_table(stripped.splitlines(), require_repro_header=True):
            return []

        return [
            CheckResult(
                rule_id=self.rule_id,
                severity="warning",
                message="Paper README.md lacks a Markdown table mapping paper results to configs/scripts.",
                path=readme,
                hint="Add a '## Reproducing Paper Results' table listing Paper Table | Config | Script | Expected Result.",
            )
        ]


class RK205ReadmeCitation:
    rule_id = "RK205"
    description = "Paper README.md should include a Citation section."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        loaded = _load_readme(context)
        if loaded is None:
            return []
        text, sections, _ = loaded
        readme = find_root_file(context.root, ("README.md",))
        has_heading = bool(_find_matching_indices(sections, _CITATION_KW))
        has_bibtex = any(tag in text.lower() for tag in ("@misc{", "@article{", "@inproceedings{"))
        if not (has_heading or has_bibtex):
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="info",
                    message="Paper README.md does not include a Citation / BibTeX section.",
                    path=readme,
                    hint="Add a '## Citation' section with a BibTeX entry.",
                )
            ]
        return []


class RK206DocCommandHardcodedPaths:
    rule_id = "RK206"
    description = "Avoid machine-specific absolute paths inside README/REPRODUCE command blocks."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        results: list[CheckResult] = []
        for candidate in (("README.md",), ("REPRODUCE.md",)):
            doc_path = find_root_file(context.root, candidate)
            if doc_path is None:
                continue
            text = read_text_safely(doc_path)
            if text is None:
                continue
            for lineno, line in iter_command_code_block_lines(text):
                matched = find_hardcoded_path(line, rule_id=self.rule_id)
                if matched is not None:
                    results.append(
                        CheckResult(
                            rule_id=self.rule_id,
                            severity="warning",
                            message=(
                                "Hardcoded local absolute path in documentation command block "
                                f"({matched!r})."
                            ),
                            path=doc_path,
                            line=lineno,
                            hint=(
                                "Replace personal machine paths with generic placeholders "
                                "(e.g. $DATA_DIR, python) in runnable command blocks."
                            ),
                        )
                    )
        return results


README_RULES = (
    RK201ReadmeInstall(),
    RK202ReadmeQuickStart(),
    RK203ReadmeDataPrep(),
    RK204ReadmeReproTable(),
    RK205ReadmeCitation(),
    RK206DocCommandHardcodedPaths(),
)
