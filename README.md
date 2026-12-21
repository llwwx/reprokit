# reprokit

**Scaffold research repositories and audit reproducibility before release.**

[![CI](https://github.com/llwwx/reprokit/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/llwwx/reprokit/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-238636)](LICENSE)

**English** · [简体中文](README.zh-CN.md)

Do not release only a training script. reprokit combines a practical repository scaffold (`init`) with a static reproducibility audit (`check`) for dependencies, entry points, evaluation contracts, and artifact hygiene. It does not import PyTorch or execute target code during checks.

- `minimal`: lightweight structured Python project.
- `paper`: publication structure with layered configs, run scripts, reproducibility guide, model card and citation.
- `check`: six rule families, JSON reports and CI gating.

<p align="center"><img src="docs/assets/demo-check.svg" width="840" alt="reprokit check terminal demo"></p>

## Install and verify

~~~bash
git clone https://github.com/llwwx/reprokit.git
cd reprokit
python -m pip install .
~~~

~~~bash
reprokit init ./my-exp --preset minimal --yes --no-git
reprokit check ./my-exp
~~~

~~~text
Summary: 0 error(s), 0 warning(s), 0 info    Status: PASS
No issues detected.
~~~
Actual audit of the generated default scaffold, not proof of reproducible scientific results. Substitute your existing repository path to audit it.

## Quick Start: Generate a paper-ready layout

The generated code is a starter scaffold, not a paper algorithm. Install the generated project dependencies and exercise the example entry point:

~~~bash
reprokit init ./my-paper --preset paper --paper-title "Reproducible ViT" --yes
cd my-paper
python -m pip install -e ".[dev]"
python -m my_paper.main --mode eval --output-dir outputs/table1
python -m pytest
~~~

<a id="why-reprokit"></a>
## 🎯 Why `reprokit`?

When a reviewer or collaborator opens a research repository, credibility is decided in the first three minutes: **Can I run it? Can I map paper tables to commands? Can I trust the results and hygiene?**

| Dimension | Ad-hoc Research Repository | `reprokit` Repository |
| :--- | :--- | :--- |
| **How to run** | Missing dependency manifest, monolithic `main.py`, copy-pasted personal venv paths in README | Clean `src/` package + `pyproject.toml`, env-driven `scripts/` (`$DATA_DIR`), runnable `python -m <pkg>.main` & `pytest` from day one |
| **How to reproduce** | Undocumented hyperparameters; reviewers cannot trace which command reproduces Table 1 vs. Table 2 | Layered `configs/` (`default.yaml`, `model/`, `data/`, `train/`, `experiments/`), `REPRODUCE.md`, and README paper-table ↔ config ↔ script mapping |
| **Trust & hygiene** | Hardcoded `/home/...` or `D:\...` paths, accidental 200 MB `.pt`/`.npz` commits, missing `LICENSE` / `CITATION.cff`, stdout-only metrics | Static `RK1xx`–`RK6xx` audit catches local paths & tracked binaries, standardized checkpoint `.meta.json` + machine-readable `eval.json`, explicit `TBD` compliance checklist |

> [!TIP]
> **Design Philosophy:** `reprokit` is pure Python, runs static checks in milliseconds without importing PyTorch or executing untrusted code, and imposes zero framework lock-in. Following PyTorch's official guidance, it targets **reproducible scientific conclusions within documented tolerances** rather than claiming impossible cross-hardware bit-for-bit determinism.

---

<a id="init"></a>
## 🏗️ `reprokit init` — Two-Tier Project Scaffold

Choose between a lightweight engineering baseline (`minimal`) and a conference/journal release layout (`paper`), with every optional module independently toggleable.

| Preset | Included Layout | Default Modules |
| :--- | :--- | :--- |
| **`minimal`** | `src/<pkg>/`, `configs/default.yaml`, `scripts/run.sh`, `tests/`, `README.md`, `LICENSE`, `.gitignore`, `pyproject.toml` | `logging=on`, `config=on`, `tests=on`, `dl=off`, `git=on` |
| **`paper`** | Everything in `minimal`, plus layered `configs/` (`model/`, `data/`, `train/`, `experiments/`), env-driven `scripts/`, `data/` & `checkpoints/` READMEs, `outputs/.gitkeep`, `eval_io.py` (`eval.json`), `REPRODUCE.md`, `MODEL_CARD.md`, `CITATION.cff`, `.github/ISSUE_TEMPLATE/` | `logging=on`, `config=on`, `tests=on`, `dl=on`, `git=on` |

**Common workflows:**

```bash
# Interactive wizard (prompts only for options not supplied via flags)
reprokit init

# Minimal engineering project with optional DL checkpoint + seed utilities
reprokit init ./my-exp --preset minimal --dl --yes

# Paper release repo with TBD license placeholder (pending advisor / university IP review)
reprokit init ./my-paper --preset paper --license TBD --paper-title "My Paper" --yes

# Overlay your own custom templates by target relative path (e.g. README.md.j2, configs/default.yaml.j2)
reprokit init ./my-paper --preset paper --template-dir ./my-templates --yes
```

Toggle any module explicitly: `--logging/--no-logging`, `--config/--no-config`, `--tests/--no-tests`, `--dl/--no-dl`, `--git/--no-git`.

<details>
<summary>📂 View generated directory trees (<code>minimal</code> vs. <code>paper</code>)</summary>

#### `minimal` preset

```text
my-minimal-exp/
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
├── configs/
│   └── default.yaml              # YAML config with dot-key --set overrides
├── scripts/
│   └── run.sh                    # LF-only wrapper invoking python -m <pkg>.main
├── src/my_minimal_exp/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py                 # Optional [--config/--no-config]
│   └── logger.py                 # Optional [--logging/--no-logging]
└── tests/                        # Optional [--tests/--no-tests]
    ├── test_smoke.py
    ├── test_config.py
    └── test_logger.py
```

#### `paper` preset

```text
my-paper/
├── .github/
│   └── ISSUE_TEMPLATE/
│       ├── bug_report.md
│       └── reproduction.md
├── .gitignore                    # Ignores data/*, checkpoints/*, outputs/* & weight binaries while tracking READMEs
├── CITATION.cff                  # GitHub native Cite metadata
├── LICENSE                       # MIT / Apache-2.0 / BSD-3-Clause / TBD placeholder
├── MODEL_CARD.md                 # Intended use, data, metrics & limitations
├── README.md                     # Complete paper README + Table-to-Script map + 4-item Pre-Release Checklist
├── REPRODUCE.md                  # Hardware, env versions, per-table commands & tolerances
├── pyproject.toml
├── configs/
│   ├── default.yaml
│   ├── model/default.yaml
│   ├── data/default.yaml
│   ├── train/default.yaml
│   └── experiments/table1_main.yaml
├── scripts/
│   ├── train.sh                  # Reads $DATA_DIR / $OUTPUT_DIR; no hardcoded paths
│   ├── eval.sh                   # Outputs machine-readable eval.json
│   └── reproduce_table1.sh
├── data/README.md                # Dataset layout & redistribution checklist (no raw data)
├── checkpoints/README.md         # Versioned URLs & SHA256 table (no weights committed)
├── outputs/.gitkeep              # Run artifacts & eval.json (gitignored)
├── docs/.gitkeep
├── assets/.gitkeep
├── src/my_paper/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── logger.py
│   ├── eval_io.py                # Enforces standardized eval.json contract
│   ├── seed.py                   # Optional [--dl/--no-dl] RNG seeding helper
│   └── checkpoint.py             # Optional [--dl/--no-dl] JSON/torch checkpoint + .meta.json sidecar
└── tests/
    ├── test_smoke.py
    ├── test_config.py
    ├── test_logger.py
    ├── test_eval_io.py
    └── test_dl.py
```

</details>

---

<a id="check"></a>
## 🩺 `reprokit check` — Static Reproducibility Audit

Audit any existing repository in sub-second time — accelerated natively by `git ls-files` so ignored gigabyte datasets and output folders are never traversed.

```bash
# Auto-detect profile (grouped output; collapses >5 hits per rule)
reprokit check .

# Full paper-release strict gate (treats warnings as failures -> exit code 1)
reprokit check . --preset paper --strict

# Expand all collapsed findings
reprokit check . --preset paper --verbose

# Ignore specific rules & emit pure machine-readable JSON for CI
reprokit check . --preset paper --ignore RK502 --ignore RK503 --format json
```

- **Exit codes:** `0` pass · `1` check failed (`error > 0`, or `warning > 0` with `--strict`) · `2` invalid CLI options or missing target path.
- **Inline suppression:** add `# reprokit: ignore` (or `# reprokit: ignore RK301`) on intentional lines for `RK206` / `RK301` / `RK302`.

### Rule Groups Overview

| Group | Rule IDs | What It Audits |
| :--- | :--- | :--- |
| **Governance & Structure** | `RK101`–`RK108` | `README.md`, `LICENSE`, `.gitignore`, dependency manifest; plus `REPRODUCE.md`, `CITATION.cff`, `MODEL_CARD.md`, and layered `configs/`/`scripts/` for `paper` |
| **README & Docs** | `RK201`–`RK206` | Installation commands, Quick Start / Reproduction commands, Data Preparation, paper table ↔ config/script mapping, Citation, and hardcoded local paths inside shell command blocks |
| **Code & Config Smells** | `RK301`–`RK303` | Hardcoded local absolute paths (excludes URIs like `gs://`/`hf://`/`s3://`, comments, `tests/`, regex literals, and scans `.ipynb` code cells only), raw `pickle` in checkpoint modules, CRLF in `scripts/*.sh` |
| **Repository Hygiene** | `RK401`–`RK403` | Git-tracked or unignored large files (>20 MB) & weight/data binaries (`.pt`, `.pth`, `.ckpt`, `.safetensors`, `.onnx`, `.h5`, `.parquet`), `paper` `.gitignore` coverage for `data/`, `checkpoints/`, `outputs/` |
| **Pre-Release Placeholders** | `RK501`–`RK503` | `TBD` license status, unchecked pre-release checklists & whole-word `TBD` in release docs (excludes Issue templates), draft venue/repo placeholders |
| **`eval.json` Contract** | `RK601`–`RK602` | Required schema fields (`experiment`, `split`, `metrics`, `seed`, `config_path`, `git_commit`, `timestamp_utc`) and clean `git_commit` provenance |

<details>
<summary>📋 Full rule reference (25 rules: <code>RK101</code>–<code>RK602</code>) &amp; <code>eval.json</code> schema</summary>

| Rule ID | Scope | Level | Description |
| :--- | :---: | :---: | :--- |
| `RK101` | all | `ERROR` | Root `README.md` must exist and be non-empty |
| `RK102` | all | `ERROR` | Root `LICENSE` file must exist and be non-empty |
| `RK103` | all | `WARN` | Root `.gitignore` exists with basic Python cache ignores (`__pycache__/`, `*.py[cod]`) |
| `RK104` | all | `WARN` | Dependency/environment manifest exists (`pyproject.toml`, `requirements*.txt`, `environment.yml`, etc.) |
| `RK105` | `paper` | `ERROR` | `REPRODUCE.md` must exist and be non-empty |
| `RK106` | `paper` | `WARN` | `CITATION.cff` exists with `cff-version`, `title`, and `authors` |
| `RK107` | `paper` | `WARN` | `MODEL_CARD.md` exists and is non-empty |
| `RK108` | `paper` | `WARN` | Layered `configs/` or `scripts/` directory separates experiments from library code |
| `RK201` | all | `WARN` | `README.md` includes an Installation / Environment section with install commands |
| `RK202` | all | `WARN` | `README.md` includes a Quick Start / Usage / Reproduction section with runnable code block |
| `RK203` | `paper` | `WARN` | `README.md` includes a Data Preparation section |
| `RK204` | `paper` | `WARN` | `README.md` contains a Markdown table mapping paper results to configs/scripts |
| `RK205` | `paper` | `INFO` | `README.md` includes a Citation / BibTeX section |
| `RK206` | all | `WARN` | Avoid machine-specific absolute paths inside `README.md` / `REPRODUCE.md` command code blocks |
| `RK301` | all | `ERROR` | Disallow hardcoded local absolute paths (`/home/<user>/`, `/Users/<user>/`, `/root/`, `/mnt/<drive>/`, `X:\`, `X:/`) in `src/`, `scripts/`, `configs/`, and `.ipynb` code cells |
| `RK302` | all | `WARN` | Avoid raw `pickle.load`/`pickle.dump` inside checkpoint modules |
| `RK303` | `paper` | `INFO` | `scripts/*.sh` should use LF line endings (not Windows CRLF) |
| `RK401` | all | `ERROR` | Disallow git-tracked large files (`--max-file-mb`, default `20` MB) or model/data binaries |
| `RK402` | all | `WARN` | Warn on unignored large files or model/data binaries in the working directory |
| `RK403` | `paper` | `WARN` | `.gitignore` covers contents of `data/`, `checkpoints/`, and `outputs/` |
| `RK501` | all | `WARN` | `LICENSE` still contains a `TBD` placeholder |
| `RK502` | `paper` | `WARN` | Release docs still contain unchecked `- [ ]` checklists or whole-word `TBD` placeholders |
| `RK503` | `paper` | `INFO` | `CITATION.cff` or `README.md` still contains draft venue/repo placeholders |
| `RK601` | all | `ERROR` | Discovered `eval.json` (bounded depth 4 under `outputs/` or `--eval-json`) must satisfy the 7-field schema |
| `RK602` | all | `INFO` | `eval.json` records `git_commit` as `"unknown"` or ending with `"-dirty"` |

#### Standardized `eval.json` Contract (`RK601`)

```json
{
  "experiment": "table1_main",
  "split": "test",
  "metrics": {
    "accuracy": 84.2,
    "f1": 83.7
  },
  "seed": 42,
  "config_path": "configs/experiments/table1_main.yaml",
  "git_commit": "92783de",
  "timestamp_utc": "2026-12-15T12:00:00+00:00"
}
```

</details>

---

<a id="ci"></a>
## 🤖 GitHub Actions & `pre-commit`

### Pre-commit Hook

Add to `.pre-commit-config.yaml` in any research repository:

```yaml
repos:
  - repo: https://github.com/llwwx/reprokit
    rev: v0.2.0
    hooks:
      - id: reprokit-check          # Standard mode (fails on ERROR)
      # - id: reprokit-check-strict # Pre-release gate (fails on ERROR or WARN)
```

### GitHub Actions

```yaml
name: Reproducibility Check

on: [push, pull_request]

jobs:
  reprokit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - name: Audit repository with reprokit
        run: |
          uvx --from git+https://github.com/llwwx/reprokit@v0.2.0 \
            reprokit check . --strict --format json > reprokit-report.json
```

---


## Scope & troubleshooting

Static PASS is not proof of scientific reproducibility: researchers must fill in data, model checkpoints, hyperparameters and evaluation tolerances. For a non-empty target choose a new directory; only use `--force` for intended overwrites, and outside-target paths are rejected.

## Contributing

Provide a minimal failing project layout, rule ID, command and output. Install `python -m pip install ".[dev]"` and run `python -m pytest`.

[Report an issue](https://github.com/llwwx/reprokit/issues) · [MIT License](LICENSE)
