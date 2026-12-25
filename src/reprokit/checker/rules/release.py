"""RK5xx: Pre-release compliance and placeholder checks (never ERROR)."""

from __future__ import annotations

import re

from reprokit.checker.collector import find_root_file, read_text_safely
from reprokit.checker.models import CheckContext, CheckPreset, CheckResult
from reprokit.checker.rules.readme import strip_fenced_code_blocks

ALL_PRESETS: tuple[CheckPreset, ...] = ("minimal", "paper")
PAPER_ONLY: tuple[CheckPreset, ...] = ("paper",)

_TBD_WORD_RE = re.compile(r"\bTBD\b")
_UNCHECKED_BOX_RE = re.compile(r"^\s*-\s*\[\s\]\s+")

RELEASE_DOC_PATHS: tuple[str, ...] = (
    "README.md",
    "REPRODUCE.md",
    "MODEL_CARD.md",
    "checkpoints/README.md",
    "data/README.md",
)

_CITATION_PLACEHOLDERS: tuple[str, ...] = (
    "Preprint / Under Review",
    "<your-username>",
    "# TODO:",
)


class RK501LicenseTbdPlaceholder:
    rule_id = "RK501"
    description = "Warn when LICENSE is still a TBD placeholder."
    applies_to = ALL_PRESETS

    def run(self, context: CheckContext) -> list[CheckResult]:
        lic = find_root_file(context.root, ("LICENSE", "LICENSE.md", "LICENSE.txt"))
        if lic is None:
            return []
        text = read_text_safely(lic)
        if text is None:
            return []
        if "license status: tbd" in text.lower() or _TBD_WORD_RE.search(text):
            return [
                CheckResult(
                    rule_id=self.rule_id,
                    severity="warning",
                    message="LICENSE still contains a TBD placeholder.",
                    path=lic,
                    line=1,
                    hint="Confirm open-source license policy with advisor/institution and replace LICENSE before release.",
                )
            ]
        return []


class RK502ReleaseDocsPlaceholders:
    rule_id = "RK502"
    description = "Warn when paper release docs still contain unchecked checklists or TBD tokens."
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        results: list[CheckResult] = []
        for rel_path in RELEASE_DOC_PATHS:
            doc_path = context.root.joinpath(*rel_path.split("/"))
            if not doc_path.is_file():
                continue

            raw_text = read_text_safely(doc_path)
            if raw_text is None:
                continue
            stripped_lines = strip_fenced_code_blocks(raw_text).splitlines()

            first_line: int | None = None
            unchecked_count = 0
            tbd_count = 0

            for lineno, line in enumerate(stripped_lines, start=1):
                is_unchecked = bool(_UNCHECKED_BOX_RE.match(line))
                tbd_matches = _TBD_WORD_RE.findall(line)
                if is_unchecked:
                    unchecked_count += 1
                    if first_line is None:
                        first_line = lineno
                if tbd_matches:
                    tbd_count += len(tbd_matches)
                    if first_line is None:
                        first_line = lineno

            if unchecked_count > 0 or tbd_count > 0:
                details: list[str] = []
                if unchecked_count:
                    details.append(f"{unchecked_count} unchecked checklist item(s)")
                if tbd_count:
                    details.append(f"{tbd_count} TBD placeholder(s)")
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="warning",
                        message=f"Pending pre-release items found: {', '.join(details)}.",
                        path=doc_path,
                        line=first_line,
                        hint="Replace TBD links/metrics and complete checklist items before public release.",
                    )
                )
        return results


class RK503CitationAndRepoPlaceholders:
    rule_id = "RK503"
    description = (
        "Inform when CITATION.cff or README.md still contains draft venue/repo placeholders."
    )
    applies_to = PAPER_ONLY

    def run(self, context: CheckContext) -> list[CheckResult]:
        results: list[CheckResult] = []
        for rel_path in ("CITATION.cff", "README.md"):
            fpath = context.root / rel_path
            if not fpath.is_file():
                continue
            raw_text = read_text_safely(fpath)
            if raw_text is None:
                continue
            lines = raw_text.splitlines()
            found: list[str] = []
            first_line: int | None = None
            for lineno, line in enumerate(lines, start=1):
                for marker in _CITATION_PLACEHOLDERS:
                    if marker in line:
                        if marker not in found:
                            found.append(marker)
                        if first_line is None:
                            first_line = lineno
            if found:
                results.append(
                    CheckResult(
                        rule_id=self.rule_id,
                        severity="info",
                        message=f"Draft citation/repository placeholder(s) present: {', '.join(found)}.",
                        path=fpath,
                        line=first_line,
                        hint="Update venue, BibTeX/CITATION.cff, and repository URL upon paper acceptance.",
                    )
                )
        return results


RELEASE_RULES = (
    RK501LicenseTbdPlaceholder(),
    RK502ReleaseDocsPlaceholders(),
    RK503CitationAndRepoPlaceholders(),
)
