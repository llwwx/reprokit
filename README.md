# reprokit

**Pass the first-three-minutes trustworthiness test for every research & Python repository.**

Most paper repositories lose credibility not because the model is weak, but because a reviewer or researcher opening the repo cannot answer three questions in the first three minutes:

1. **How do I run it?** (environment versions, data layout, single entry command)
2. **How do I reproduce the paper results?** (paper table ↔ config ↔ script ↔ expected interval)
3. **How trustworthy is this repository?** (no hardcoded local paths, no accidentally committed checkpoints, clear `LICENSE`, `CITATION.cff`, `MODEL_CARD.md`, and machine-readable `eval.json`)

`reprokit` turns a high-standard reproducibility blueprint into two lightweight CLI commands:

- **`reprokit init`** — Scaffold a clean, immediately runnable `minimal` or `paper` repository in one command.
- **`reprokit check`** — Statically audit any existing repository for reproducibility gaps, hardcoded paths, tracked binaries, and `eval.json` schema compliance.

## Installation

Requires Python `>=3.10`.

```bash
# Zero-install instant audit with uvx
uvx reprokit check .

# Global CLI install (recommended)
uv tool install reprokit
# or with pipx:
pipx install reprokit

# Local editable install from source
git clone https://github.com/llwwx/reprokit.git
cd reprokit
uv pip install -e ".[dev]"
```

## Quick Start

### 1. Audit an existing repository (`reprokit check`)

```bash
# Auto-detect minimal vs paper profile (collapses >5 hits per rule; pass --verbose / -v to expand all)
reprokit check .

# Strict pre-release / CI gate (warnings fail with exit code 1)
reprokit check . --strict

# Machine-readable JSON output for CI pipelines (always full results)
reprokit check . --preset paper --format json --ignore RK503
```

Example terminal output:

```text
┌────────────────────────────── reprokit check ───────────────────────────────┐
│ Target:  ./my-paper-repo                                                    │
│ Preset:  paper (auto)    Mode: standard                                     │
│ Summary: 0 error(s), 1 warning(s), 1 info    Status: PASS (with warnings)   │
└─────────────────────────────────────────────────────────────────────────────┘

[WARN] RK502 - Warn when paper release docs still contain unchecked checklists or TBD tokens (1 match)
  Hint: Replace TBD links/metrics and complete checklist items before public release.
  - README.md:134: Pending pre-release items found: 4 unchecked checklist item(s).

[INFO] RK503 - Inform when CITATION.cff or README.md still contains draft venue/repo placeholders (1 match)
  Hint: Update venue, BibTeX/CITATION.cff, and repository URL upon paper acceptance.
  - CITATION.cff:5: Draft citation/repository placeholder(s) present.
```

### 2. Scaffold a new repository (`reprokit init`)

```bash
# Interactive wizard
reprokit init

# Non-interactive minimal Python engineering project
reprokit init ./my-minimal-exp --preset minimal --yes

# Non-interactive research paper release repository
reprokit init ./my-paper-repo \
  --preset paper \
  --paper-title "Reproducible Vision Transformer" \
  --venue "CVPR 2026" \
  --yes

# Override built-in templates by target relative path (e.g. README.md.j2, configs/default.yaml.j2)
reprokit init ./my-exp --preset paper --template-dir ./my-templates --yes
```

## Presets & Optional Modules (`reprokit init`)

| Preset | Included Structure | Default Modules |
| :--- | :--- | :--- |
| `minimal` | `src/`, `configs/default.yaml`, `scripts/run.sh`, `tests/`, `README.md`, `LICENSE`, `.gitignore`, `pyproject.toml` | `logging=on`, `config=on`, `tests=on`, `dl=off`, `git=on` |
| `paper` | Everything in `minimal`, plus layered `configs/` (`model/`, `data/`, `train/`, `experiments/`), env-driven `scripts/`, `data/` & `checkpoints/` READMEs, `outputs/.gitkeep`, `eval_io.py` (`eval.json`), `REPRODUCE.md`, `MODEL_CARD.md`, `CITATION.cff`, `.github/ISSUE_TEMPLATE/` | `logging=on`, `config=on`, `tests=on`, `dl=on`, `git=on` |

All optional modules can be toggled via flags: `--logging/--no-logging`, `--config/--no-config`, `--tests/--no-tests`, `--dl/--no-dl`, `--git/--no-git`.

## Static Check Rules (`reprokit check`)

| Rule Group | IDs | What It Checks |
| :--- | :--- | :--- |
| Governance & Structure | `RK101`–`RK108` | `README.md`, `LICENSE`, `.gitignore`, dependency manifest; plus `REPRODUCE.md`, `CITATION.cff`, `MODEL_CARD.md`, and layered `configs/`/`scripts/` for `paper` |
| README & Docs | `RK201`–`RK206` | Installation commands, Quick Start / Reproduction commands, Data Preparation, paper table ↔ config/script mapping, Citation, and hardcoded local paths inside shell command blocks (skips `text`/`json`/`yaml` display blocks) |
| Code & Config Smells | `RK301`–`RK303` | Hardcoded local absolute paths (excludes URIs like `gs://`/`hf://`/`s3://`, comments, `tests/`, and scans `.ipynb` code cells only), raw `pickle` in checkpoint modules, CRLF in `scripts/*.sh` |
| Repository Hygiene | `RK401`–`RK403` | Git-tracked or unignored large files & model/data binaries (git-accelerated via `git ls-files`), `paper` `.gitignore` coverage for `data/`, `checkpoints/`, `outputs/` |
| Pre-Release Placeholders | `RK501`–`RK503` | `TBD` license status, unchecked checklists & whole-word `TBD` in release docs, draft venue/repo placeholders |
| `eval.json` Contract | `RK601`–`RK602` | Required fields (`experiment`, `split`, `metrics`, `seed`, `config_path`, `git_commit`, `timestamp_utc`) and clean `git_commit` provenance |

**Exit codes:** `0` pass · `1` check failed (`error > 0`, or `warning > 0` under `--strict`) · `2` invalid CLI options or missing target path.

Suppress an intentional line in `RK206`/`RK301`/`RK302` with `# reprokit: ignore` (or `# reprokit: ignore RK301`).

## Pre-commit & GitHub Actions Integration

### Pre-commit

Add to your repository's `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/llwwx/reprokit
    rev: v0.2.0
    hooks:
      - id: reprokit-check        # or: reprokit-check-strict
```

### GitHub Actions

```yaml
- name: Run reprokit reproducibility check
  run: uvx reprokit check . --strict --format json > reprokit-report.json
```

## License

MIT — see [`LICENSE`](LICENSE).
