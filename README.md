# Chatbot-RSI: Automated Multi-Agent Development of a Pure-Python Offline Chinese Chatbot

Can coding agents build and iteratively improve a multi-turn Chinese chatbot from a 0-score starter stub (**B0**) when **language models only write code during development** and the exported program runs offline on CPU using only the **Python 3.10 standard library** (zero neural weights, zero third-party packages, zero network calls)?

## Launch in PenguinHarness (Copy & Paste Prompts)

Paste one block into PenguinHarness or another coding agent with workspace access.
Live runs use paid model requests. To check the published scores offline, [run L0](#reproduce-l0--l1--l2).

在 PenguinHarness 或能访问工作区的编码助手中新建对话，复制下方任一语言的完整提示词。
正式运行会产生模型费用。只想复核已发表的分数，可直接[运行 L0](#reproduce-l0--l1--l2)。

### 1. One-Shot Prompt · 一次启动完整实验

**English**

```text
Start at B0 and aim for 34 rounds of multi-agent coding.
Build an offline Chinese chatbot with six coding agents.
Run at most four tasks in parallel over four scheduling passes.
Budget 256 model requests in total and at most eight per task.

Use development failures to guide edits. Self-check before committing.
Integrate candidates one at a time. Retest 240 development dialogues
and 45 live checkpoints. Revert any loss of a previous pass and
send the failure details to the next task.

Freeze the shortlist and select on 96 validation dialogues.
Lock the winner and test it once on 96 held-out dialogues.
Only then replay B0 and each retained version across all splits.
A 34-round run has 35 checkpoints including B0.

Export summary.json, results.tsv and trajectory_full.json.
If Round 22 exists, compare its development–test gap with the final gap.
Analyze all 14 skills and produce English and Chinese PDF reports.

Use the current Chatbot-RSI checkout or clone it from
https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi
Choose a compatible host. Verify isolation before launching.
If the budget runs out, report the actual rounds and stop reason.
```

**中文**

```text
从 B0 开始，启动多 Agent 代码演进，目标 34 轮，构建离线中文对话机器人。
6 个 Agent 分工开发，最多 4 路并发，调度 4 轮。
总预算 256 次模型请求，每项任务最多 8 次。

每轮先根据开发集错题修改代码，提交前自检。
依次合入候选修改，复测 240 道开发题和 45 个对话检查点。
若原先通过的任一项失分，撤回修改，将失败原因交给下一轮。

开发结束后冻结候选清单，用 96 道验证题选版。
锁定最终版本，再用 96 道独立测试题盲测一次。
盲测后回放 B0 和每轮保留版在三套题库上的得分，完成 34 轮时共 35 个记录点。

导出 summary.json、results.tsv 和 trajectory_full.json。
若有第 22 轮记录，比较该轮和最终版的开发集与测试集通过率差距。
分析 14 类任务的拟合情况，生成中英文 PDF 报告。

使用当前工作区的 Chatbot-RSI，缺少仓库时先克隆
https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi
按当前系统选择运行环境，预检通过并隔离评测数据后再启动。
预算不足时记录实际轮数和停止原因，按实测结果报告。
```

### 2. Step-by-Step Prompts (Four Stages)

Use these prompts in order if you want to inspect each stage. Choose this route **instead of restarting a completed run**.
The full launcher can proceed directly from development to independent evaluation.

如需逐步查看结果，可在同一对话中依次发送以下四段提示词。完整启动器会自动衔接独立评测，第 3 步先核对运行状态，避免重复盲测。

<details>
<summary>English · Check → Code → Test → Report</summary>

#### 1. Prepare the data and six coding roles

```text
Open Chatbot-RSI in the workspace or clone it from
https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi

Check the host and follow docs/controller-operations.md.
Verify the service and model, simulate the workflow and check deck hashes.
Give coding agents access only to development items.
Keep validation, test and probe files with the isolated evaluator.
Register all six coding roles and check a fresh run ID.
Report the host, isolation checks and budget without starting model tasks.
```

#### 2. Iterate on development feedback

```text
Use the checked configuration. Target 34 coding rounds from B0.
Allow four concurrent tasks, four passes and 256 requests in total.
Limit each task to eight requests. Self-check before every commit.

Integrate each change on the latest retained version.
Retest 240 development dialogues and 45 live checkpoints.
Revert any regression. Record the reply, module and reason.
Save each retained version, score and request count.

Freeze handoff.json. Report the stop reason and acceptances by role.
If the launcher begins evaluation automatically, monitor the same run.
```

#### 3. Lock the winner before testing

```text
Check evaluation status against this run’s frozen handoff.json.
Read completed results or wait for an active evaluation. Never retest.

If evaluation has not started, have the independent evaluator compare
B1 and the shortlisted versions on 96 validation dialogues.
Write the winning commit to final-lock.json.
Test the locked version once on 96 held-out dialogues.
Score each split’s 12 additional probes separately.

After testing, replay B0 and all retained versions across the three splits.
Export summary.json, results.tsv and trajectory_full.json.
Keep replay results out of the coding loop.
```

#### 4. Report this run in both languages

```text
Read this run’s summary.json, results.tsv and trajectory_full.json.
Plot pass and error rates for all splits. Label retrospective scores.
If Round 22 exists, compare its development–test gap with the final gap.
Analyze the 14 skills using actual inputs, code changes and replies.

In a separate directory, update the figures and both report sources.
Preserve the published results. Check tables and prose against this run.
Run python3 -B report/build_reports.py and return both PDF paths.
Identify any missing dependencies or unmeasured results.
```

</details>

<details>
<summary>中文 · 预检 → 演进 → 评测 → 报告</summary>

#### 1. 准备题库与六个编码角色

```text
在当前工作区打开 Chatbot-RSI。若还没有仓库，请先克隆
https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi

检测当前系统，按 docs/controller-operations.md 选择执行环境。
核对服务与模型，运行环境检查、模拟流程和题库指纹校验。
让编码 Agent 只能访问开发题，验证集、测试集及附加题由评测端保管。
注册六个编码角色，使用新运行编号完成启动前检查。
返回运行环境、隔离检查结果和预算，先不发起模型调用。
```

#### 2. 按开发集反馈迭代

```text
沿用通过预检的配置，从 B0 启动多 Agent 代码演进，目标 34 轮。
最多 4 路并发，调度 4 轮，总预算 256 次请求，单任务最多 8 次。

每次提交前运行自检。控制器逐个合入候选修改，
在最新保留版上复测 240 道开发题和 45 个对话检查点。
旧题失分立即回退，保留错误回复、涉及模块和回退原因。
按实际完成的任务保存各轮保留版、得分和请求数。

停止时冻结 handoff.json，报告停止原因和各角色的保留次数。
如果启动器已自动进入独立评测，跟踪同一次运行。
```

#### 3. 先锁定版本，再做一次盲测

```text
用本次运行冻结的 handoff.json 核对独立评测进度。
已有评测记录时读取结果，正在评测时等待完成，不重复盲测。

若尚未启动评测，由独立评测端比较 B1 和入围版本。
使用 96 道验证题选定最终版，写入 final-lock.json。
只对锁定版执行一次 96 道独立测试题的盲测。
两套题库各自的 12 道附加题单列计分。

盲测结束后，再回放 B0 和每轮保留版在三套题库上的得分。
导出 summary.json、results.tsv 和 trajectory_full.json。
回放分数只用于分析，不再交给编码 Agent。
```

#### 4. 用本次数据生成中英文报告

```text
读取本次运行的 summary.json、results.tsv 和 trajectory_full.json。
画出三套题库的通过率与错误率曲线，标明验证和测试成绩来自事后回放。
若有第 22 轮记录，比较该轮和最终版的开发集与测试集通过率差距。
按 14 类任务分析拟合情况，用真实输入、代码改动和回复解释得失。

在独立目录更新图表和中英文报告源文件，保留仓库原始结果。
核对表格和正文后运行 python3 -B report/build_reports.py。
返回两份 PDF 的路径。缺少依赖或数据时说明未完成的部分。
```

</details>

<details>
<summary>Host and setup notes · 不同系统如何运行</summary>

**Offline verification.** Run `python -X utf8 -B scripts/reproduce_l0.py` at the repository root with Python 3.10+ on Windows, macOS or Linux. Use `python3` if that is your interpreter name. No model service is required.

**Live development.** The supplied controller uses Linux user namespaces, Bubblewrap and separate development and evaluation accounts. Use a compatible Linux host, WSL on Windows, or a Linux VM or remote host from macOS. Run the full preflight on that host. If the isolation checks fail, stop before any billable work. See [environment setup](docs/reproduction-guide.md) and the [full launcher](docs/controller-operations.md). The PDF build also needs XeLaTeX.

**离线复核。** Windows、macOS 或 Linux 上使用 Python 3.10+，在仓库根目录执行 `python -X utf8 -B scripts/reproduce_l0.py`。若解释器名为 `python3`，请替换命令中的 `python`。无需模型服务。

**重新开发。** 仓库控制器依赖 Linux 用户命名空间、Bubblewrap 和独立的开发及评测账号。Linux 可直接使用满足条件的主机，Windows 可用 WSL，macOS 可连接 Linux 虚拟机或远程主机。在执行端完成[环境准备](docs/reproduction-guide.md)与[完整预检](docs/controller-operations.md)，隔离检查通过后再启动。编译 PDF 还需要 XeLaTeX。

</details>

---

## Main Results (`B0 -> B1 -> R22 -> Final`)

In a 1-hour unattended run on **PenguinHarness** (`34` coding tasks, `260` `deepseek-flash` requests across up to `4` parallel tasks over `4` passes), six specialized coding lanes evolved a 0-score starter stub (`B0`, commit `76d4c2281eca`) into a 26-file, 2,612-line standard-library program (`Final`, commit `dfa1e66d6036`), with **32 of 34 rounds passing the zero-regression gate (94.1%)**:

- **Public Development (`n = 240` + `45` 4-turn live checks):** Passed dialogues rose from `0/240 (0.0%)` to **`130/240 (54.2%)`**, hitting **`233/388 (60.1%)`** keypoints and passing **`45/45 (100%)`** 4-turn live-dialogue checks (`0.0%` fallback abstain rate).
- **Independent Validation (`n = 96`) & Held-Out Test (`n = 96`):** Passed **`31/96 (32.3%)`** on Validation (`65/149` keypoints) and **`34/96 (35.4%)`** on Test (**`70/146 (47.9%)`** keypoints, `11/24` partial multi-turn pairs, `5/24` strict pairs).
- **Underfitting vs. Overfitting Diagnosis:** Test error did not rebound in the retrospective replay, and final development error was `45.8%`. The development–test pass-rate gap was **8.3 percentage points at Round 22 (`157` requests)** and **18.8 percentage points at the final version**. The 14 question types fall into **Good Fit (4 types)**, **Surface-Phrasing Overfitting (6 types)**, and **Capacity Underfitting (4 types)**.

**Technical Reports (PDF + LaTeX source):**
[**English Report (`Chatbot-RSI-v1.0-Report-EN.pdf`)**](report/Chatbot-RSI-v1.0-Report-EN.pdf) ·
[**中文实验报告 (`Chatbot-RSI-v1.0-Report-ZH-CN.pdf`)**](report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf) ·
[**LaTeX & Figure Scripts (`report/`)**](report/) ·
[**Evolved Final Bot (`results/bot-final/`)**](results/bot-final/)

![Pass-rate and keypoint hit-rate trajectories across Development, Validation, and Test](report/figures/fig3_trajectory.svg)

![Development and test errors in replay, the pass-rate gap, and gains in selected rounds](report/figures/fig4_fitting_regime.svg)

![Three fitting regimes across all 14 question types split into three side-by-side panels](report/figures/fig5_skill_regimes.svg)

[Run summary](results/summary.json) · [Retrospective replay](report/trajectory_full.json)

| Metric | Dev `B0` (`76d4c2`) | Dev `B1` (`607b54`) | Dev `R22` (`bc1050`) | Dev `Final` (`dfa1e6`) | Val `Final` (`dfa1e6`) | Test `R22` (`bc1050`) | **Test `Final` (`dfa1e6`)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Dialogues Passed (Pass Rate)** | `0/240 (0.0%)` | `1/240 (0.4%)` | `80/240 (33.3%)` | `130/240 (54.2%)` | `31/96 (32.3%)` | `24/96 (25.0%)` | **`34/96 (35.4%)`** |
| **Error Rate ($100\% - \text{Pass}$)** | `100.0%` | `99.6%` | `66.7%` | `45.8%` | `67.7%` | `75.0%` | **`64.6%`** |
| **Keypoints Hit** | `0/388 (0.0%)` | `1/388 (0.3%)` | `144/388 (37.1%)` | `233/388 (60.1%)` | `65/149 (43.6%)` | `53/146 (36.3%)` | **`70/146 (47.9%)`** |
| **Dev–Test Scissor Gap $\Delta$** | `0.0%` | `-0.6%` | **`8.3%` (Co-fit)** | **`18.8%` (Widened)** | `21.9%` (Val gap) | `8.3%` | **`18.8%` (KP gap `12.2%`)** |
| **Multi-Turn Pairs ($\ge 1$ side)** | `0/60 (0.0%)` | `0/60 (0.0%)` | `19/60 (31.7%)` | `31/60 (51.7%)` | `9/24 (37.5%)` | `7/24 (29.2%)` | **`11/24 (45.8%)`** |
| **Multi-Turn Pairs (Both A & B)** | `0/60 (0.0%)` | `0/60 (0.0%)` | `17/60 (28.3%)` | `29/60 (48.3%)` | `4/24 (16.7%)` | `3/24 (12.5%)` | **`5/24 (20.8%)`** |
| **Single-Turn Objective / Everyday** | `0/75` / `0/45` | `1/75` / `0/45` | `25/75` / `19/45` | `40/75` / `30/45` | `11/30` / `7/18` | `8/30` / `6/18` | **`10/30` / `8/18`** |
| **4-Turn Live Checks / Abstain** | `0/45` / `100%` | `0/45` / `99.6%` | `45/45` / `0.0%` | `45/45` / `0.0%` | `--` / `0.0%` | `--` / `0.0%` | **`--` / `0.0%`** |

### Per-Lane Delivery and Acceptance Funnel

| Coding Lane | Assigned Module Path | Dispatched | Valid Commits | Accepted (`keep`) | Reverted (`regression`) | Net Dev Gain | Model Requests |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `answer_routing` | `bot/answer_routing.py` | 6 | 6 | **6 (100%)** | 0 | `+36` | 48 |
| `formatting` | `bot/lanes/formatting/` | 7 | 7 | **7 (100%)** | 0 | `+26` | 52 |
| `followup` | `bot/lanes/followup/` | 7 | 7 | **7 (100%)** | 0 | `+23` | 56 |
| `reasoning` | `bot/lanes/reasoning/` | 6 | 6 | **6 (100%)** | 0 | `+22` | 47 |
| `dialogue_state` | `bot/memory.py`, `bot/lanes/dialogue_state/` | 4 | 4 | **4 (100%)** | 0 | `+14` | 29 |
| `knowledge` | `bot/knowledge.py` | 4 | 3 | **2 (50%)** | 1 (`R06*`) | `+9` | 28 |
| **Total** | **`bot/` (26 files, 2,612 LOC)** | **34** | **33 (97.1%)** | **32 (94.1%)** | **1** | **`+130`** | **`260 / 264`** |

Net Dev Gain is recomputed from [`results/results.tsv`](results/results.tsv) in kept-round order: each kept round credits the difference from the previous kept version to the lane that ran it (`+130` in total); reverted and unsubmitted rounds credit nothing. Report Figure 7b is generated from the same ledger.

---

## Reproduce (`L0 / L1 / L2`)

Three reproduction levels, from instant CPU verification to full dataset regeneration:

| Level | What it reproduces | Command | Time | Cost |
| :--- | :--- | :--- | :--- | :--- |
| **`L0`** | Verify all 3 benchmark splits (`development`, `validation`, `test`), run the evolved `B0`, `B1`, and `Final` bots on CPU, and verify exact match with `results/summary.json` | `python3 -B scripts/reproduce_l0.py` | ~2 s on CPU | None |
| **`L1`** | Re-run the 34-round multi-agent RSI coding loop from `B0` and evaluate on Validation and Test | See [Reproduction Guide (`docs/reproduction-guide.md`)](docs/reproduction-guide.md) or paste the **One-Shot Prompt** above in PenguinHarness | ~1 hour in the published run | 260 `deepseek-flash` requests in that run |
| **`L2`** | Author, perturb, and blind-review the 3-split Chinese dialogue benchmark (`432` main items + `36` robustness probes + `45` 4-turn checks) | Scripts & audit logs in [`benchmark/authoring/`](benchmark/authoring/) | ~2 hours | Model API calls |

### Quick Interactive Chat with the Evolved Chatbot (`L0`, Pure Python 3.10 Stdlib)

```bash
python3 -B - <<'PY'
import sys
sys.path.insert(0, "results/bot-final")
from bot.bot import Bot

bot = Bot()
history = []
for msg in [
    "家里玄关台面老是堆满杂物，看着很烦。",
    "主要是两双常穿的鞋和钥匙没地方放。",
    "预算两百以内，还不能打孔，怎么布置？",
    "想买个超薄鞋柜，怎么跟房东商量？",
]:
    history.append(msg)
    reply = bot.reply(tuple(history))
    history.append(reply)
    print(f"User: {msg}\nBot : {reply}\n")
PY
```

---

## Repository Structure (`main`)

All raw benchmark splits, evolved chatbot code snapshots, round-by-round evaluation ledgers, and bilingual report sources are committed directly in the repository:

| Path | Contents |
| :--- | :--- |
| [`benchmark/`](benchmark/) | All three splits and robustness probes (`development.json`, `validation.json`, `test.json`, `*-robustness.json`), 4-turn live checkpoints (`public-checkpoints.json`), deterministic rule grader (`rule_score.py`, `metrics.py`), fingerprint verifier (`verify_corpus.py`), and corpus authoring scripts (`benchmark/authoring/`) |
| [`results/bot-final/`](results/bot-final/) | Locked **Final** pure-Python offline Chinese chatbot (`dfa1e66d6036`, 26 files, 2,612 lines under `bot/`) |
| [`results/milestones/`](results/milestones/) | Side-by-side source snapshots of `B0` (`76d4c2281eca`), `B1` (`607b54d45108`), and `Final` (`dfa1e66d6036`) |
| [`results/`](results/) | Complete 34-round experiment ledger (`summary.json`, `summary.md`, `results.tsv`, `PLAN.md`, `dispatch.json`, `trajectory_full.json`), per-round JSON records (`rounds/round-01.json..round-35.json`), chronological Markdown reports (`reports/rounds/round-01.md..round-35.md`), and auto-evolved `agent-skills/` & `agent-memory/` |
| [`report/`](report/) | Bilingual technical reports ([`Chatbot-RSI-v1.0-Report-EN.pdf`](report/Chatbot-RSI-v1.0-Report-EN.pdf), [`Chatbot-RSI-v1.0-Report-ZH-CN.pdf`](report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf)), LaTeX sources (`.tex`), and vector figures (`report/figures/`) |
| [`controller/`](controller/) | Multi-agent scheduler (`main.py`), WSL account-isolated launcher (`launch_wsl.py`), Bubblewrap sandbox worker (`worker.py`, `workflow.py`), pre-commit self-check (`self_check.py`), and zero-model fake-chain preflight (`preflight_chain.py`) |
| [`penguin/`](penguin/) & [`prompts/`](prompts/) | PenguinHarness role registrations (`projects.json`, `configure.py`), native RSI skill (`skills/dialogue-autoresearch-rsi/SKILL.md`), and shared system prompt (`prompts/system.md`) |
| [`scripts/reproduce_l0.py`](scripts/reproduce_l0.py) | One-command CPU verification of all benchmark splits and exact `B0 / B1 / Final` score reproduction |
| [`docs/`](docs/) | [Experiment Design](docs/experiment-design.md) · [Benchmark & Metrics](docs/benchmark-and-metrics.md) · [Reproduction Guide](docs/reproduction-guide.md) · [Controller Operations](docs/controller-operations.md) · [Roles & Concurrency](docs/roles-and-concurrency.md) · [PenguinHarness Setup](docs/penguin-setup-and-handoff.md) |

## License

Apache-2.0 ([`LICENSE`](LICENSE)).
