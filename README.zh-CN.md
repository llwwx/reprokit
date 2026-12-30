<div align="center">

[English](README.md) · **简体中文** · [CI](https://github.com/llwwx/reprokit/actions/workflows/ci.yml) · [许可](LICENSE)

<img src="assets/banner.zh-CN.svg" alt="reprokit · 合作者能从头搭好环境吗？" width="100%">

**搭建研究项目，或检查已有仓库的安装说明、机器专属路径和评估指标，交付前发现复现缺口。**

[一分钟检查](#一分钟检查论文表格所需的指标) · [搭建项目](#init) · [检查仓库](#check) · [为什么需要 reprokit？](#为什么需要-reprokit) · [安装与快速上手](#安装与快速上手) · [解读结果](#解读结果) · [输入、输出与退出码](#输入输出与退出码) · [发布前验证](#发布前验证)

</div>

## 一分钟检查论文表格所需的指标

要把测试集准确率写进论文，先确认每份评估文件都记录了该指标。克隆仓库后，在仓库根目录用 Python 3.10 或更新版本运行以下命令。

```bash
python -m pip install .
reprokit check . --eval-json examples/evaluation.json --require-metric accuracy --format json
```

[样例文件](examples/evaluation.json) 中有 `"metrics": {"accuracy": 0.875}`。报告的 `"passed": true` 表示检查通过。样例的 `git_commit` 是 `unknown`，所以仍会有一条 RK602 溯源提示。把命令中的 `accuracy` 改成 `f1` 后，退出码为 `1`，以下是 RK601 的消息原文。

```text
Missing required metric(s): 'f1'.
```

<img src="assets/concept.zh-CN.svg" alt="样例记录了 accuracy 0.875。要求 f1 时触发 RK601，两份报告都提示来源提交未知。" width="100%">

> 指标存在时仍可能缺少版本记录。发布表格前，建议在干净的提交上重跑并保存来源。

这项静态检查不执行训练，也无法核实准确率是否算对。


## 为什么需要 reprokit？

说明文档漏了安装命令、训练脚本依赖本机路径、共享代码包丢了许可证。这些交付问题都值得在请合作者复现实验之前排查。

| 要交付的内容 | 从这里开始 |
| --- | --- |
| 新项目 | 用 [init](#init) 选择最小模板或论文模板。 |
| 已有实验 | 用 [check](#check) 找出需要复核的规则与路径。 |
| 论文结果 | 要求评估记录包含表格所用的指标，再核对来源提示。 |

## 安装与快速上手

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
这是真实运行的默认模板静态检查结果；并非论文算法复现认证。需要检查现有仓库时将路径替换成目标目录。

<img src="assets/demo.zh-CN.svg" alt="两次严格检查对比。去掉最小项目的 LICENSE 后退出码从 0 变为 1，并报告 RK102。" width="100%">

第一次严格检查使用刚生成的最小项目。第二次使用缺少根目录 `LICENSE` 的临时副本，结果由 RK102 标出缺失路径。

[查看示例论文项目的完整检查结果](docs/assets/demo-check.svg)，其中包括缺少的复现说明、本地路径和大文件。安装后，在仓库根目录执行 `python scripts/gen_demo_svg.py` 可重新生成这张图。

## 解读结果

检查器选择模板规则，收集问题并按严重程度计数。严格模式会把警告也视为失败。请从待审查仓库根目录运行。静态检查无法证明训练或评估结果一致。

```python
from pathlib import Path

from reprokit.checker import CheckOptions, run_checks

report = run_checks(Path("."), CheckOptions(strict=True))
print(report.summary_counts())
assert report.passed
```

安装后可将这条命令加入 CI，检查示例是否通过。

```bash
reprokit check . --strict
```

## 输入、输出与退出码

| 项目 | 约束 |
| --- | --- |
| `init --preset` | 在新目录选择 `minimal` 或 `paper`。可加 `--no-git` 跳过 Git 初始化。 |
| `check --strict` | 有错误或警告就失败。只有提示时依旧通过。 |
| `--format json` | 读取 `summary` 和 `results`。每条问题包含规则编号和严重程度。 |

`0` 检查通过 · `1` 检查未通过 · `2` 参数无效或目标不存在。

示例报告中的部分字段

```json
{"preset": "minimal", "strict": true, "passed": false, "summary": {"error": 1, "warning": 0, "info": 0}}
```

## 快速开始：初始化完整论文仓库

生成的代码是示例工程，不是论文训练方法。按需求安装模板的依赖并执行演示评估：

```bash
reprokit init ./my-paper --preset paper --paper-title "Reproducible ViT" --yes
cd my-paper
python -m pip install -e ".[dev]"
python -m my_paper.main --mode eval --output-dir outputs/table1
python -m pytest
```

## 项目模板与检查范围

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

检查器优先用 `git ls-files` 枚举代码。评估文件单独查找，即使 Git 忽略了 `outputs/` 也会检查。扫描时间取决于目录大小和文件内容。

### 在 CI 中要求评估结果

新建项目可以暂时没有评估文件。准备交付时，`--require-eval` 要求至少一份记录。重复使用 `--require-metric` 会同时启用这一要求，并检查每份文件的所有指定指标。

```bash
reprokit check . --require-metric accuracy --require-metric f1 --format json
```

- 自动查找 `outputs/` 根目录和最多四层子目录中的 `eval.json`。可重复添加 `--eval-json PATH`，相对路径以运行命令的目录为准。同一路径只检查一次。
- `metrics` 的键区分大小写，点号表示字面字符。参数会去除首尾空白并合并重复项。值必须是有限的 JSON 数字，允许 `0`，拒绝布尔值、字符串与 `null`。
- RK601 始终拒绝重复 JSON 键和非有限数字。文件或指标缺失导致退出码 `1`。显式指定的文件不存在、指标名为空或要求评估却忽略 RK601 时退出码为 `2`。
- Python API 对应 `CheckOptions(require_eval=True, required_metrics=("accuracy", "f1"))`。命令会检查发现的每份记录，但无法判断是否缺了某个预期的随机种子。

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
| `RK601` | all | `ERROR` | 对发现的 `eval.json`（`outputs/` 最大深度 4 层或 `--eval-json` 指定）校验 7 项固定契约字段及按需指定的数值指标 |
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
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951
      - name: Audit repository with reprokit
        run: |
          uvx --from git+https://github.com/llwwx/reprokit@v0.2.0 \
            reprokit check . --strict --format json > reprokit-report.json
```

---

## 边界与排查

静态通过不能证明实验可复现。真实数据、权重、超参数与评估容差必须由研究者补全。若目标目录非空，先更换路径；只有明确需要覆盖时才用 `--force`，它仍拒绝写到目标之外。

## 贡献

提交失败的最小目录、规则 ID、运行命令与输出。执行 `python -m pip install ".[dev]"` 和 `python -m pytest`。

[提交问题](https://github.com/llwwx/reprokit/issues) · [MIT 许可证](LICENSE)

## 发布前验证

<img src="assets/badges.zh-CN.svg" height="22" alt="reprokit 0.2.0 · Python · Typer + Rich + Questionary + Jinja2 · Ruff">

在独立环境中，从干净的仓库根目录运行。完整平台组合见 [CI 配置](.github/workflows/ci.yml)。

```bash
python -m pip install ".[dev]" build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m pytest -v
python -m build
python tools/check_release.py dist
```

## 开源许可

[MIT](LICENSE)
