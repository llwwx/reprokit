<div align="center">

<h1>reprokit</h1>

<p><strong>让每个 Python 与机器学习论文代码仓库，稳过开源“前三分钟可信度”检验。</strong></p>

<p>
  <a href="https://github.com/llwwx/reprokit/actions/workflows/ci.yml">
    <img src="https://github.com/llwwx/reprokit/actions/workflows/ci.yml/badge.svg" alt="CI Status">
  </a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/license-MIT-2ea44f" alt="License: MIT">
  </a>
  <a href="https://github.com/astral-sh/ruff">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Code Style: Ruff">
  </a>
</p>

<p>
  <a href="README.md">English</a> | <strong>简体中文</strong>
</p>

<p>
  <a href="#quick-start">快速上手</a> •
  <a href="#why-reprokit">设计动机</a> •
  <a href="#init">脚手架 (<code>init</code>)</a> •
  <a href="#check">静态体检 (<code>check</code>)</a> •
  <a href="#ci">CI 与 Pre-commit</a>
</p>

<br>

<img src="docs/assets/demo-check.svg" width="840" alt="reprokit check 终端演示">

</div>

---

<a id="quick-start"></a>
## ⚡ 30 秒快速上手

### 安装与一键体检存量仓库

无需本地安装，通过 `uvx` 直接从 GitHub 体检当前仓库：

```bash
uvx --from git+https://github.com/llwwx/reprokit reprokit check .
```

全局安装为独立命令行工具：

```bash
# 推荐（uv）
uv tool install git+https://github.com/llwwx/reprokit

# 或使用 pipx
pipx install git+https://github.com/llwwx/reprokit
```

### 三行命令初始化并跑通论文级代码仓库

```bash
reprokit init ./my-paper --preset paper --paper-title "Reproducible ViT" --venue "CVPR 2026" --yes
cd my-paper && pip install -e ".[dev]"
python -m my_paper.main --mode eval --output-dir outputs/table1 && pytest
```

---

<a id="why-reprokit"></a>
## 🎯 为什么需要 `reprokit`？

论文仓库看起来不够专业，往往不是模型不好，而是审稿人或复现者点开仓库的前三分钟里找不到三件事：**代码怎么跑、论文表格怎么复现、这个仓库可信到什么程度。**

| 维度 | 典型散装论文仓库 | `reprokit` 标准仓库 |
| :--- | :--- | :--- |
| **怎么跑（环境与入口）** | 缺依赖声明，所有逻辑塞进单文件 `main.py`，README 里写死作者个人环境路径 | 标准 `src/` 包结构 + `pyproject.toml`，环境变量驱动的 `scripts/`（`$DATA_DIR`），开箱即跑 `python -m <pkg>.main` 与 `pytest` |
| **怎么复现（表格映射）** | 超参散落各处，复现者找不到 Table 1 / 消融实验分别对应哪条命令和配置 | 分层 `configs/`（`default.yaml`、`model/`、`data/`、`train/`、`experiments/`）、`REPRODUCE.md` 与 README 论文表格 ↔ 配置 ↔ 脚本映射表 |
| **可信度与卫生** | 代码残留 `/home/...` 或 `D:\...` 本机路径、误提交几百 MB 权重/中间文件、无 `LICENSE`/`CITATION.cff`、指标只打终端不落盘 | `RK1xx`–`RK6xx` 静态拦截硬编码路径与大文件风险，统一 checkpoint `.meta.json` 与机器可读 `eval.json`，内置待人工确认的 `TBD` 合规清单 |

> [!TIP]
> **设计哲学：** `reprokit` 纯 Python 实现、零深度学习框架强绑定，静态体检不执行目标仓库代码、毫秒级返回。遵循 PyTorch 官方复现边界认知，它追求的是**“实验结论在约定容差内可复现”**，而非虚构跨硬件、跨驱动的逐 bit 一致。

---

<a id="init"></a>
## 🏗️ `reprokit init` — 双档位项目脚手架

提供 `minimal`（日常实验 / 轻量工程）与 `paper`（顶会 / 期刊开源标准）两套预设，所有可选模块均可独立开关。

| 预设档位 | 包含的核心结构 | 默认模块开关 |
| :--- | :--- | :--- |
| **`minimal`** | `src/<pkg>/`、`configs/default.yaml`、`scripts/run.sh`、`tests/`、`README.md`、`LICENSE`、`.gitignore`、`pyproject.toml` | `logging=开`、`config=开`、`tests=开`、`dl=关`、`git=开` |
| **`paper`** | 包含 `minimal` 全部内容，并补齐分层 `configs/`（`model/`、`data/`、`train/`、`experiments/`）、环境变量脚本 `scripts/`、`data/` 与 `checkpoints/` 说明占位、`outputs/.gitkeep`、`eval_io.py`（`eval.json`）、`REPRODUCE.md`、`MODEL_CARD.md`、`CITATION.cff`、`.github/ISSUE_TEMPLATE/` | `logging=开`、`config=开`、`tests=开`、`dl=开`、`git=开` |

**常用初始化场景：**

```bash
# 交互式向导（已通过参数传入的项自动跳过，不再重复提问）
reprokit init

# 轻量工程项目 + 按需开启 DL 工具（JSON/torch checkpoint + 随机种子工具）
reprokit init ./my-exp --preset minimal --dl --yes

# 论文开源仓库 + --license TBD 合规占位（方便暂需向导师或学校知识产权部门确认协议）
reprokit init ./my-paper --preset paper --license TBD --paper-title "My Paper" --yes

# 按目标相对路径覆盖自定义模板（如 README.md.j2、configs/default.yaml.j2）
reprokit init ./my-paper --preset paper --template-dir ./my-templates --yes
```

可选模块开关：`--logging/--no-logging`、`--config/--no-config`、`--tests/--no-tests`、`--dl/--no-dl`、`--git/--no-git`。

<details>
<summary>📂 展开查看生成的完整目录树（<code>minimal</code> vs. <code>paper</code>）</summary>

#### `minimal` 最小专业版

```text
my-minimal-exp/
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
├── configs/
│   └── default.yaml              # YAML 默认配置，支持 --set a.b=c 点号覆盖
├── scripts/
│   └── run.sh                    # 纯 LF 换行包装脚本，调用 python -m <pkg>.main
├── src/my_minimal_exp/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py                 # 可选 [--config/--no-config]
│   └── logger.py                 # 可选 [--logging/--no-logging]
└── tests/                        # 可选 [--tests/--no-tests]
    ├── test_smoke.py
    ├── test_config.py
    └── test_logger.py
```

#### `paper` 完整论文发布版

```text
my-paper/
├── .github/
│   └── ISSUE_TEMPLATE/
│       ├── bug_report.md
│       └── reproduction.md
├── .gitignore                    # 忽略 data/*、checkpoints/*、outputs/* 与权重后缀，同时放行说明与占位文件
├── CITATION.cff                  # GitHub 原生引用元数据
├── LICENSE                       # 支持 MIT / Apache-2.0 / BSD-3-Clause / TBD 合规占位
├── MODEL_CARD.md                 # 用途、数据、评测指标与局限性说明
├── README.md                     # 完整论文 README + 表格↔脚本映射 + 4 项发布前人工复核清单
├── REPRODUCE.md                  # 硬件、环境版本、逐表命令、预期区间与容差
├── pyproject.toml
├── configs/
│   ├── default.yaml
│   ├── model/default.yaml
│   ├── data/default.yaml
│   ├── train/default.yaml
│   └── experiments/table1_main.yaml
├── scripts/
│   ├── train.sh                  # 从 $DATA_DIR / $OUTPUT_DIR 读取路径，零绝对路径硬编码
│   ├── eval.sh                   # 输出机器可读 eval.json
│   └── reproduce_table1.sh
├── data/README.md                # 数据目录约定与第三方二次分发核对清单（不放原始数据）
├── checkpoints/README.md         # 权重版本、下载链接与 SHA256 表（不放大文件）
├── outputs/.gitkeep              # 运行产物与 eval.json 目录（已忽略）
├── docs/.gitkeep
├── assets/.gitkeep
├── src/my_paper/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── logger.py
│   ├── eval_io.py                # 固定 7 字段 eval.json 机器可读契约
│   ├── seed.py                   # 可选 [--dl/--no-dl] 随机种子封装（注明非逐 bit 一致边界）
│   └── checkpoint.py             # 可选 [--dl/--no-dl] JSON/torch 权重保存 + .meta.json 伴随元数据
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
## 🩺 `reprokit check` — 存量仓库静态复现体检

毫秒级扫描存量仓库。在 Git 仓库中原生借助 `git ls-files` 枚举文件，自动跳过海量已忽略的数据集与输出目录，不卡顿、不误报。

```bash
# 自动识别档位（按规则分组，单条规则超过 5 项自动折叠防刷屏）
reprokit check .

# 论文开源发版严格门禁（将 WARN 也视为失败 -> 退出码 1）
reprokit check . --preset paper --strict

# 展开全部折叠明细
reprokit check . --preset paper --verbose

# 按需豁免规则，并输出纯净无 ANSI 码的 JSON 给 CI 消费
reprokit check . --preset paper --ignore RK502 --ignore RK503 --format json
```

- **退出码语义：** `0` 通过 · `1` 检查不通过（存在 `ERROR`，或 `--strict` 模式下存在 `WARN`）· `2` 参数错误或目标路径不存在。
- **行内抑制：** 对 `RK206` / `RK301` / `RK302` 的合理特例行，可在行尾追加 `# reprokit: ignore`（或 `# reprokit: ignore RK301`）。

### 六大规则族总览

| 规则族 | 编号范围 | 检查重点 |
| :--- | :--- | :--- |
| **治理与结构** | `RK101`–`RK108` | `README.md`、`LICENSE`、`.gitignore`、依赖声明；论文档位另查 `REPRODUCE.md`、`CITATION.cff`、`MODEL_CARD.md` 与 `configs/`/`scripts/` 分层 |
| **文档与命令** | `RK201`–`RK206` | 安装步骤、快速开始/复现命令、数据准备、论文表格↔配置/脚本映射表、引用区块，以及文档命令代码块内的本机绝对路径 |
| **代码坏味道** | `RK301`–`RK303` | 硬编码本机绝对路径（排除 `gs://`/`hf://`/`s3://` 等 URI、注释、`tests/`、正则字符类，仅扫 `.ipynb` 代码单元）、checkpoint 裸 `pickle`、`scripts/*.sh` CRLF 换行 |
| **仓库卫生** | `RK401`–`RK403` | Git 已跟踪或未忽略的大文件（默认 >20 MB）及权重/数据二进制（`.pt`/`.pth`/`.ckpt`/`.safetensors`/`.onnx`/`.h5`/`.parquet`），以及论文档位 `.gitignore` 目录规则 |
| **发布前占位** | `RK501`–`RK503` | `TBD` 协议占位、发布文档内未勾选 `- [ ]` 清单与整词 `TBD`（排除 Issue 模板）、草稿会议与仓库链接占位 |
| **`eval.json` 契约** | `RK601`–`RK602` | `eval.json` 7 项核心字段契约校验（`experiment`、`split`、`metrics`、`seed`、`config_path`、`git_commit`、`timestamp_utc`）与 `git_commit` 干净提交溯源提示 |

<details>
<summary>📋 展开查看全部 25 条规则明细（<code>RK101</code>–<code>RK602</code>）与 <code>eval.json</code> 契约示例</summary>

| 规则 ID | 适用档位 | 默认级别 | 检查说明 |
| :--- | :---: | :---: | :--- |
| `RK101` | all | `ERROR` | 根目录存在且非空的 `README.md` |
| `RK102` | all | `ERROR` | 根目录存在且非空的 `LICENSE` |
| `RK103` | all | `WARN` | 根目录存在 `.gitignore` 且包含基础 Python 缓存忽略规则（`__pycache__/`、`*.py[cod]`） |
| `RK104` | all | `WARN` | 存在依赖/环境声明（`pyproject.toml`、`requirements*.txt`、`environment.yml` 等） |
| `RK105` | `paper` | `ERROR` | 存在且非空的 `REPRODUCE.md` |
| `RK106` | `paper` | `WARN` | 存在 `CITATION.cff` 且包含 `cff-version`、`title`、`authors` |
| `RK107` | `paper` | `WARN` | 存在且非空的 `MODEL_CARD.md` |
| `RK108` | `paper` | `WARN` | 具备 `configs/` 或 `scripts/` 分层，避免全部逻辑堆砌在单文件 `main.py` |
| `RK201` | all | `WARN` | `README.md` 包含安装/环境章节与安装命令 |
| `RK202` | all | `WARN` | `README.md` 包含快速开始/使用/复现章节与可运行命令代码块 |
| `RK203` | `paper` | `WARN` | `README.md` 包含数据准备章节 |
| `RK204` | `paper` | `WARN` | `README.md` 包含论文表格与配置/脚本的 Markdown 映射表 |
| `RK205` | `paper` | `INFO` | `README.md` 包含引用 / BibTeX 章节 |
| `RK206` | all | `WARN` | 禁止在 `README.md` / `REPRODUCE.md` 的命令围栏代码块内写死本机绝对路径（自动跳过 `text`/`json`/`yaml` 展示块） |
| `RK301` | all | `ERROR` | 拦截 `src/`、`scripts/`、`configs/` 及 `.ipynb` 代码单元中的硬编码本机绝对路径（`/home/<user>/`、`/Users/<user>/`、`/root/`、`/mnt/<drive>/`、`X:\`、`X:/`） |
| `RK302` | all | `WARN` | 提示 checkpoint 模块中直接使用 `pickle.load`/`pickle.dump` 的安全与可读性风险 |
| `RK303` | `paper` | `INFO` | 提示 `scripts/*.sh` 含 Windows CRLF 换行符 |
| `RK401` | all | `ERROR` | 拦截已被 Git 跟踪的超大文件（`--max-file-mb`，默认 `20` MB）或模型/数据二进制 |
| `RK402` | all | `WARN` | 提示工作区中未被 `.gitignore` 忽略的大文件或权重/数据二进制 |
| `RK403` | `paper` | `WARN` | 检查 `.gitignore` 是否覆盖 `data/`、`checkpoints/`、`outputs/` 目录内容 |
| `RK501` | all | `WARN` | 提示 `LICENSE` 仍为 `TBD` 占位状态 |
| `RK502` | `paper` | `WARN` | 提示发布文档中仍有未勾选 `- [ ]` 清单项或整词 `TBD` 占位 |
| `RK503` | `paper` | `INFO` | 提示 `CITATION.cff` 或 `README.md` 仍含草稿会议/仓库占位 |
| `RK601` | all | `ERROR` | 对发现的 `eval.json`（`outputs/` 最大深度 4 层或 `--eval-json` 指定）校验 7 项固定契约字段 |
| `RK602` | all | `INFO` | 提示 `eval.json` 的 `git_commit` 为 `"unknown"` 或带 `"-dirty"` 脏工作区标记 |

#### 标准 `eval.json` 机器可读契约（`RK601`）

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
## 🤖 GitHub Actions 与 `pre-commit` 集成

### Pre-commit 钩子

在科研仓库根目录的 `.pre-commit-config.yaml` 中加入：

```yaml
repos:
  - repo: https://github.com/llwwx/reprokit
    rev: v0.2.0
    hooks:
      - id: reprokit-check          # 默认模式（仅 ERROR 阻断）
      # - id: reprokit-check-strict # 发布门禁（ERROR 或 WARN 均阻断）
```

### GitHub Actions 工作流

```yaml
name: Reproducibility Check

on: [push, pull_request]

jobs:
  reprokit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - name: Run reprokit check
        run: |
          uvx --from git+https://github.com/llwwx/reprokit@v0.2.0 \
            reprokit check . --strict --format json > reprokit-report.json
```

---

## 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源。Copyright (c) 2026 llwwx.
