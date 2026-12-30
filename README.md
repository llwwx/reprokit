<div align="center">

**English** · [简体中文](README.zh-CN.md) · [CI](https://github.com/llwwx/reprokit/actions/workflows/ci.yml) · [License](LICENSE)

<img src="assets/banner.svg" alt="reprokit · Can the next lab reproduce your setup?" width="100%">

**Scaffold a research project or audit a checkout for missing setup steps, machine-specific paths and missing evaluation metrics.**

[One-minute check](#check-a-result-for-a-paper-table-in-one-minute) · [Scaffold](#init) · [Audit](#check) · [Why reprokit?](#why-reprokit) · [Installation and quick start](#installation-and-quick-start) · [Reading the result](#reading-the-result) · [Input, output and exit codes](#input-output-and-exit-codes) · [Release checks](#release-checks)

</div>

## Check a result for a paper table in one minute

Before copying test accuracy into a paper, check that every evaluation records it. From the root of this checkout with Python 3.10 or newer, run

```bash
python -m pip install .
reprokit check . --eval-json examples/evaluation.json --require-metric accuracy --format json
```

The [sample record](examples/evaluation.json) contains `"metrics": {"accuracy": 0.875}`. The report includes `"passed": true` and an RK602 provenance note because the sample has `git_commit` set to `unknown`. Change `accuracy` to `f1` to get exit code `1` and this RK601 message.

```text
Missing required metric(s): 'f1'.
```

<img src="assets/concept.svg" alt="The example records accuracy 0.875. Asking for f1 fails with RK601. Both reports note that the source commit is unknown." width="100%">

> A metric key can be present even when the source revision is unknown. Rerun from a clean commit to improve provenance before publishing the table.

The check reads files without running training. It cannot verify how the accuracy was computed.


## Why reprokit?

A README omits the install command. A training script assumes a local path. A shared archive loses its license. Catch these handoff problems before asking a collaborator to repeat an experiment.

| Before sharing | Start here |
| --- | --- |
| A new project | Use [init](#init) to choose the minimal or paper preset. |
| An existing experiment | Use [check](#check) to identify the exact rule and path to review. |
| A paper result | Require the metric used in the table, then read its provenance note. |

## Installation and quick start

```bash
git clone https://github.com/llwwx/reprokit.git
cd reprokit
python -m pip install .
```

```bash
reprokit init ./my-exp --preset minimal --yes --no-git
reprokit check ./my-exp
```

```text
Summary: 0 error(s), 0 warning(s), 0 info    Status: PASS
No issues detected.
```
This output comes from the generated minimal project. To check an existing experiment, replace `./my-exp` with its path. A static audit cannot verify the scientific result.

<img src="assets/demo.svg" alt="Two strict checks of a minimal scaffold. Omitting LICENSE changes the exit from 0 to 1 and triggers RK102." width="100%">

The first strict check targets the fresh minimal scaffold. The second uses a temporary copy with its root `LICENSE` omitted. RK102 reports that missing path.

See the [full audit of a synthetic paper project](docs/assets/demo-check.svg). It includes setup omissions, local paths and large artifacts. From the checkout, regenerate it with `python scripts/gen_demo_svg.py` after installation.

## Reading the result

The runner selects a preset, gathers findings and counts them by severity. Strict mode treats warnings as failures. Run from the checkout you want to audit. A static pass cannot establish training or evaluation equivalence.

```python
from pathlib import Path

from reprokit.checker import CheckOptions, run_checks

report = run_checks(Path("."), CheckOptions(strict=True))
print(report.summary_counts())
assert report.passed
```

After installing the package, this command can gate a CI job.

```bash
reprokit check . --strict
```

## Input, output and exit codes

| Item | Contract |
| --- | --- |
| `init --preset` | Use `minimal` or `paper` in a new project directory. Add `--no-git` to skip Git initialization. |
| `check --strict` | Fail on errors and warnings. Informational findings alone still pass. |
| `--format json` | Parse `summary` and `results`. Each finding contains a rule ID and severity. |

`0` audit passed · `1` audit failed · `2` invalid option or missing target.

Selected fields from the example report

```json
{"preset": "minimal", "strict": true, "passed": false, "summary": {"error": 1, "warning": 0, "info": 0}}
```

## Quick Start: Generate a paper-ready layout

The generated code is a starter scaffold, not a paper algorithm. Install the generated project dependencies and exercise the example entry point:

```bash
reprokit init ./my-paper --preset paper --paper-title "Reproducible ViT" --yes
cd my-paper
python -m pip install -e ".[dev]"
python -m my_paper.main --mode eval --output-dir outputs/table1
python -m pytest
```

## Scaffolds and audit scope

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

The checker prefers `git ls-files` for code discovery. It scans evaluations separately, even if Git ignores `outputs/`. Scan time depends on directory size and file contents.

### Require results in CI

New projects can pass without evaluations. For a release, add `--require-eval` to demand at least one record. Repeating `--require-metric` implies this requirement and checks every named metric in **every** evaluation file.

```bash
reprokit check . --require-metric accuracy --require-metric f1 --format json
```

- Discovery covers `eval.json` in `outputs/` and up to four directory levels below it. Repeat `--eval-json PATH` to include extra files, relative to the command's working directory. Each resolved path is checked once.
- Keys directly under `metrics` are case-sensitive. Dots are literal. Metric arguments are trimmed and deduplicated. Finite JSON numbers, including `0`, pass. Booleans, strings and `null` fail.
- RK601 always rejects duplicate keys and non-finite numbers. Missing evaluations or metrics fail with exit code `1`. A missing explicit file, blank metric name or conflicting `--ignore RK601` gives `2`.
- In Python, use `CheckOptions(require_eval=True, required_metrics=("accuracy", "f1"))`. The gate checks discovered records. It cannot infer which seeds you intended to run.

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
| `RK601` | all | `ERROR` | Discovered `eval.json` (bounded depth 4 under `outputs/` or `--eval-json`) must satisfy the 7-field schema and any requested numeric metrics |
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
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951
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

## Release checks

<img src="assets/badges.svg" height="22" alt="reprokit 0.2.0 · Python · Typer + Rich + Questionary + Jinja2 · Ruff">

Run from a fresh checkout in an isolated environment. See the [workflow](.github/workflows/ci.yml) for the full platform matrix.

```bash
python -m pip install ".[dev]" build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m pytest -v
python -m build
python tools/check_release.py dist
```

## License

[MIT](LICENSE)
