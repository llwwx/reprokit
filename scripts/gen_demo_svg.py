"""Generate the dark-theme hero SVG terminal showcase at ``docs/assets/demo-check.svg``.

Runs the real ``reprokit check`` engine against a purely synthetic temporary repository
(``vision-transformer-exp``) so the showcase accurately reflects live CLI output
without referencing any real local project or personal path.
"""

from __future__ import annotations

import io
import tempfile
from dataclasses import replace
from html import escape
from pathlib import Path
from unittest.mock import patch

from rich.console import Console

from reprokit.checker import CheckOptions, run_checks
from reprokit.commands.check_cmd import _render_text_report

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_SVG = REPO_ROOT / "docs" / "assets" / "demo-check.svg"
DISPLAY_ROOT = Path("./vision-transformer-exp")


def _build_synthetic_repo(root: Path) -> None:
    """Populate a synthetic ML paper repository with representative findings."""
    fake_user_home = "/home" + "/alice"

    # Keep README otherwise complete so only the showcase findings fire cleanly.
    readme_lines = [
        "# Vision Transformer Experiment",
        "",
        "## Installation",
        "",
        "```bash",
        "pip install -e .",
        "```",
        "",
        "## Data Preparation",
        "",
        "See `data/README.md`.",
        "",
        "## Quick Start",
        "",
        "```bash",
        f"PY={fake_user_home}/.venv/bin/python",
        "$PY scripts/eval.py --config configs/experiments/table1.yaml",
        "```",
        "",
        "## Reproducing Paper Results",
        "",
        "| Paper Table | Config | Script | Expected Acc |",
        "| :--- | :--- | :--- | :--- |",
        "| Table 1 | configs/experiments/table1.yaml | scripts/train.py | 84.2 +/- 0.2 |",
        "",
        "## Citation",
        "",
        "```bibtex",
        "@misc{vitexp2026, title={Vision Transformer Experiment}}",
        "```",
    ]
    (root / "README.md").write_text("\n".join(readme_lines) + "\n", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        '[project]\nname = "vision-transformer-exp"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )
    (root / ".gitignore").write_text(
        "__pycache__/\n*.py[cod]\ndata/*\n!data/README.md\n"
        "checkpoints/*\n!checkpoints/README.md\noutputs/*\n!outputs/.gitkeep\n",
        encoding="utf-8",
    )
    (root / "CITATION.cff").write_text(
        "cff-version: 1.2.0\ntitle: Vision Transformer Experiment\n"
        "authors:\n  - name: Alice Researcher\n",
        encoding="utf-8",
    )
    (root / "MODEL_CARD.md").write_text(
        "# Model Card\n\nResearch baseline for Vision Transformer experiments.\n",
        encoding="utf-8",
    )
    (root / "configs" / "experiments").mkdir(parents=True, exist_ok=True)
    (root / "configs" / "experiments" / "table1.yaml").write_text(
        "seed: 42\nmodel:\n  name: vit_base\n",
        encoding="utf-8",
    )

    # Synthetic source & scripts with representative hardcoded paths in src/ and scripts/
    (root / "src" / "vit_exp").mkdir(parents=True, exist_ok=True)
    (root / "src" / "vit_exp" / "data.py").write_text(
        "\n".join(
            [
                '"""Dataset loader."""',
                f'DATA_ROOT = "{fake_user_home}/datasets/imagenet"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "scripts" / "train.py").write_text(
        "\n".join(
            [
                '"""Training runner."""',
                f'CKPT_OUT = "{fake_user_home}/runs/vit_base/ckpt"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    # Unignored large artifact & weight binaries (7 matches -> demonstrates 5-item collapse)
    (root / "results").mkdir(parents=True, exist_ok=True)
    with (root / "results" / "ablation_map.npz").open("wb") as fh:
        fh.truncate(26 * 1024 * 1024)
    (root / "results" / "vit_base_best.pt").write_bytes(b"synthetic-checkpoint-placeholder")
    (root / "results" / "vit_large_epoch300.pt").write_bytes(b"synthetic-checkpoint-placeholder")
    (root / "results" / "vit_huge_ema.safetensors").write_bytes(b"synthetic-safetensors")
    (root / "results" / "backbone_exported.onnx").write_bytes(b"synthetic-onnx-placeholder")
    (root / "results" / "features_val.parquet").write_bytes(b"synthetic-parquet-placeholder")
    (root / "results" / "embeddings_test.h5").write_bytes(b"synthetic-h5-placeholder")


def render_svg(lines: list[str]) -> str:
    """Set the captured audit on a self-contained, high-contrast terminal sheet."""
    width = max(1096, max(len(line) for line in lines) * 9 + 83)
    height = 104 + 23 * len(lines)
    groups = sum(line.startswith(("[ERROR]", "[WARN]", "[INFO]")) for line in lines)
    caption = f"Paper preset · {groups} rule groups"
    body = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xml:lang="en" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">reprokit · audit of a synthetic research project</title>',
        '<desc id="desc">A local CLI run on the vision-transformer-exp example. Paths are relative.</desc>',
        f'<rect width="{width}" height="{height}" fill="#142b30" rx="12"/>',
        f'<path d="M0 56H{width}" stroke="#4a6262"/>',
        '<g font-family="Consolas, Liberation Mono, DejaVu Sans Mono, monospace" font-size="15" xml:space="preserve" style="white-space:pre">',
        '<text x="34" y="35" fill="#eef2d6" font-weight="700">reprokit   /   CHECK</text>',
        f'<text x="{width - 34}" y="35" text-anchor="end" fill="#b6cfc5">{caption}</text>',
    ]
    palette = {"[ERROR]": "#ffad84", "[WARN]": "#f6d273", "[INFO]": "#8ce6da"}
    for i, line in enumerate(lines):
        if not line:
            continue
        y = 88 + 23 * i
        tag = line.split(maxsplit=1)[0] if line.strip() else ""
        color = palette.get(tag, "#e1ece7")
        if tag == "$":
            color = "#abefd5"
        elif line.lstrip().startswith("Hint"):
            color = "#acc6c4"
        if tag in palette:
            body.append(f'<path d="M17 {y - 13}v16" stroke="{color}" stroke-width="4"/>')
        length = 9 * len(line)
        content = escape(line).replace("  ", "&#160;&#160;")
        body.append(
            f'<text x="34" y="{y}" fill="{color}" textLength="{length}" '
            f'lengthAdjust="spacingAndGlyphs">{content}</text>'
        )
    body.extend(["</g>", "</svg>"])
    return "\n".join(body) + "\n"


def main() -> int:
    OUTPUT_SVG.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="reprokit_demo_") as tmp:
        demo_root = Path(tmp) / "vision-transformer-exp"
        demo_root.mkdir(parents=True, exist_ok=True)
        _build_synthetic_repo(demo_root)

        raw_report = run_checks(demo_root, CheckOptions(preset="paper"))

        # Rewrite paths to clean repo-relative form so no host temp path appears in the SVG.
        display_results = []
        for item in raw_report.results:
            rel_path = None
            if item.path is not None:
                rel_path = DISPLAY_ROOT / item.path.resolve().relative_to(demo_root.resolve())
            display_results.append(replace(item, path=rel_path))

        display_report = replace(
            raw_report,
            root=DISPLAY_ROOT,
            results=display_results,
        )

        recorder = Console(
            record=True,
            width=118,
            height=40,
            file=io.StringIO(),
            force_terminal=True,
            color_system="truecolor",
            legacy_windows=False,
            safe_box=True,
        )
        recorder.print(
            "[bold green]$[/bold green] [bold]reprokit check ./vision-transformer-exp --preset paper[/bold]"
        )

        with patch("reprokit.commands.check_cmd._make_console", return_value=recorder):
            _render_text_report(display_report, verbose=False)

        plain_lines = [
            line.replace("\\", "/") for line in recorder.export_text(clear=False).splitlines()
        ]
        svg = render_svg(plain_lines)
        OUTPUT_SVG.write_text(svg, encoding="utf-8", newline="\n")

        print(f"Wrote {OUTPUT_SVG} ({len(svg)} bytes, {len(plain_lines)} terminal lines)")
        for idx, line in enumerate(plain_lines, start=1):
            print(f"{idx:2d} | {line}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
