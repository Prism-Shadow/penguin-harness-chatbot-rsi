# Chatbot-RSI: Automated Multi-Agent Development of a Pure-Python Offline Chinese Chatbot

Can coding agents build and iteratively improve a multi-turn Chinese chatbot from a 0-score starter stub (**B0**) when **language models only write code during development** and the exported program runs offline on CPU using only the **Python 3.10 standard library** (zero neural weights, zero third-party packages, zero network calls)?

In a 1-hour unattended run on **PenguinHarness** (`34` coding tasks, `260` `deepseek-flash` requests across `4` parallel waves $\times$ `4` passes), six specialized coding lanes evolved a 0-score starter stub (`B0`, commit `76d4c2281eca`) into a 26-file, 2,612-line standard-library program (`Final`, commit `dfa1e66d6036`), with **32 of 34 rounds passing the zero-regression gate (94.1%)**:

- **Public Development (`n = 240` + `45` 4-turn live checks):** Passed dialogues rose from `0/240 (0.0%)` to **`130/240 (54.2%)`**, hitting **`233/388 (60.1%)`** keypoints and passing **`45/45 (100%)`** 4-turn live-dialogue checks (`0.0%` fallback abstain rate).
- **Independent Validation (`n = 96`) & Held-Out Test (`n = 96`):** Passed **`31/96 (32.3%)`** on Validation (`65/149` keypoints) and **`34/96 (35.4%)`** on Test (**`70/146 (47.9%)`** keypoints, `11/24` partial multi-turn pairs, `5/24` strict pairs).
- **Underfitting vs. Overfitting Diagnosis:** Viewed as a machine-learning error curve ($\text{Error} = 100\% - \text{Pass Rate}$), the zero-regression gate prevents any U-shaped test-error rebound while `45.8%` development error remains unsolved (**overall capacity underfitting**); however, after **Round 22 (`157` requests)**, the development–test scissor gap $\Delta$ widens from `8.3%` to **`18.8%`**, partitioning the 14 question types into **Good Fit (4 types)**, **Surface-Phrasing Overfitting (6 types)**, and **Capacity Underfitting (4 types)**.

**Technical Reports (6 pages, 7 presentation-grade figures, PDF + LaTeX source):**
[**English Report (`Chatbot-RSI-v1.0-Report-EN.pdf`)**](report/Chatbot-RSI-v1.0-Report-EN.pdf) ·
[**中文实验报告 (`Chatbot-RSI-v1.0-Report-ZH-CN.pdf`)**](report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf) ·
[**LaTeX & Figure Scripts (`report/`)**](report/) ·
[**Evolved Final Bot (`results/bot-final/`)**](results/bot-final/)

![Pass-rate and keypoint hit-rate trajectories across Development, Validation, and Test](report/figures/fig3_trajectory.svg)

![Classic ML error curve without U-turn rebound, Round 22 scissor-gap inflection, and early vs. late round gains](report/figures/fig4_fitting_regime.svg)

![Three fitting regimes across all 14 question types split into three side-by-side panels](report/figures/fig5_skill_regimes.svg)

---

## Launch in PenguinHarness (Copy & Paste Prompts)

Every prompt below is formatted as a single copy-pasteable block with no line breaks, ready to paste directly into **PenguinHarness** (`penguin chat` or the desktop app).

### 1. One-Shot End-to-End Prompt (From Preflight & Experiment to Bilingual Report)

**English (One-Shot Full Pipeline):**

```text
Clone https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi into the current workspace and run the complete Chatbot-RSI v1.0 workflow end to end: (1) run python3 -B controller/setup_repro_env.py, python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json, and python3 -B benchmark/verify_corpus.py to verify the environment, the fake-chain gates, and all three benchmark splits (development, validation, test); (2) stage benchmark/validation*.json and benchmark/test*.json into the isolated evaluator directory (mode 0700) and remove them from the optimizer checkout so coding agents only see public development data, then register the six coding lanes (dialogue_state, answer_routing, followup, knowledge, reasoning, formatting) with penguin/configure.py --apply; (3) run the 34-round multi-agent RSI optimization loop from B0 (parallel=4, passes=4, requests=256, 8 requests per task) with pre-commit self-check and whole-bot zero-regression gating, then run one-shot validation selection and held-out test evaluation to produce summary.json, results.tsv, and the full 35-snapshot trajectory across Development, Validation, and Test; (4) analyze the learning trajectory and error curves (including the Round 22 scissor-gap inflection and the 14-skill Good Fit / Phrasing Overfitting / Capacity Underfitting breakdown), generate all seven presentation-grade bilingual vector figures with report/make_figures.py, and compile both 6-page technical reports (report/Chatbot-RSI-v1.0-Report-EN.pdf and report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf) via report/build_reports.py.
```

**中文（一句话启动从做实验到写报告全流程）：**

```text
将 https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi 克隆到当前工作区，端到端执行 Chatbot-RSI v1.0 完整实验与报告生成流程：（1）运行 python3 -B controller/setup_repro_env.py、python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json 和 python3 -B benchmark/verify_corpus.py，完成环境、假数据全链路门禁及三套题库（开发集 240 题、验证集 96 题、测试集 96 题）指纹校验；（2）将 benchmark/validation*.json 与 benchmark/test*.json 移入独立评测账号的 0700 隔离目录并从开发工作区移除，调用 penguin/configure.py --apply 注册 6 个编码席位（dialogue_state、answer_routing、followup、knowledge、reasoning、formatting）；（3）从初始空壳 B0 启动 34 轮多 Agent 自动代码演进（4 路并发、4 轮调度、256 次模型请求预算、单任务 8 次请求上限，启用提交前自检与整机旧题零变错门禁），结束后在验证集上选出最终版本并在独立测试集上盲测一次，导出 summary.json、results.tsv 及全部 35 个版本在三套题库上的完整得分轨迹 trajectory_full.json；（4）基于实测数据完成误差曲线与拟合状态诊断（第 22 轮剪刀差拐点及 14 类题目的拟合良好/表面词过拟合/规则表达欠拟合三区划分），运行 python3 -B report/build_reports.py 生成全套 7 张低线密度、展示级中英双语矢量图表并编译中英文 6 页 PDF 实验报告（report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf 与 report/Chatbot-RSI-v1.0-Report-EN.pdf）。
```

---

### 2. Step-by-Step Prompts (Four Stages)

If you prefer to drive the workflow stage by stage in PenguinHarness, paste these four prompts in order:

**Step 1 — Environment, Isolation & Fake-Chain Preflight:**

```text
In this penguin-harness-chatbot-rsi workspace, run the zero-model preflight checks: execute python3 -B controller/setup_repro_env.py, python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json, and python3 -B benchmark/verify_corpus.py. Then stage benchmark/validation.json, benchmark/validation-robustness.json, benchmark/test.json, and benchmark/test-robustness.json into the evaluator account's 0700 sealed directory, remove those four files from the optimizer source checkout, register the development roles with python3 -B penguin/configure.py development --apply, and run controller/launch_wsl.py with --check-only to confirm started: false and sealed_permissions_and_hashes_checked: 4.
```

**Step 2 — 34-Round Multi-Agent RSI Code Evolution (`B0 -> Final`):**

```text
Launch the unattended multi-agent RSI optimization run in penguin-harness-chatbot-rsi by running controller/launch_wsl.py with --start-real --parallel 4 --passes 4 --requests 256 (8 model requests per task, pre-commit .local/self_check.py enabled, and whole-bot zero-regression gating on all 240 development dialogues and 45 four-turn live checkpoints). Monitor progress with controller/main.py observe and controller/report_run.py until all passes complete and handoff.json is frozen, then report the B0, B1, and dev_final scores and per-lane acceptance counts.
```

**Step 3 — Independent Validation Selection, Held-Out Test & Full Trajectory:**

```text
Using the frozen handoff.json from Step 2, run the isolated evaluator to score B1 and the shortlisted candidates on the 96 validation dialogues and 12 validation robustness probes, lock the winning Final commit, and run the one-shot test evaluation on the 96 held-out test dialogues and 12 test robustness probes. Then evaluate all 35 saved snapshots (B0 through R35) across Development, Validation, and Test to write results/summary.json, results/results.tsv, and report/trajectory_full.json, and verify all milestone numbers with python3 -B scripts/reproduce_l0.py.
```

**Step 4 — Fitting Regime Analysis, Bilingual Figures & 6-Page Technical Reports:**

```text
Using results/summary.json and report/trajectory_full.json, analyze the learning trajectory from a machine-learning error-curve perspective (identifying why the zero-regression gate prevents a U-shaped test-error rebound, why the generalization scissor gap widens from 8.3% to 18.8% after Round 22 at 157 requests, and how the 14 skills partition into Good Fit, Surface-Phrasing Overfitting, and Capacity Underfitting). Run python3 -B report/build_reports.py to generate all seven presentation-grade bilingual vector figures (report/figures/fig1..fig7 in PDF and SVG) and compile the 6-page English and Chinese technical reports (report/Chatbot-RSI-v1.0-Report-EN.pdf and report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf).
```

**中文分步提示词（Step 1 – Step 4）：**

- **第 1 步（环境、双账号隔离与假数据链路预检）：**
```text
在当前 penguin-harness-chatbot-rsi 工作区执行零模型预检：依次运行 python3 -B controller/setup_repro_env.py、python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json 和 python3 -B benchmark/verify_corpus.py；随后将 benchmark/ 下的 validation*.json 与 test*.json 放入评测账号的 0700 隔离目录并从开发端源码工作区移除，运行 python3 -B penguin/configure.py development --apply 注册 6 个开发席位，并用 controller/launch_wsl.py --check-only 确认 started: false 且 4 个封存题库权限与哈希校验通过。
```

- **第 2 步（启动 6 模块并发 34 轮 RSI 代码演进）：**
```text
使用 controller/launch_wsl.py --start-real --parallel 4 --passes 4 --requests 256 启动 34 轮无人值守多 Agent 代码演进实验（单任务上限 8 次请求，开启提交前 .local/self_check.py 自检及 240 道开发题 + 45 个四轮对话的整机零变错门禁）。在运行结束并冻结 handoff.json 后，用 controller/report_run.py 汇总 B0、B1 与最终开发版得分及 6 个席位的提交接受率。
```

- **第 3 步（独立验证集选模、测试集盲测与 35 版本全轨迹复算）：**
```text
基于冻结的 handoff.json 运行独立评测流程：先在 96 道验证题与 12 道验证鲁棒性探针上对比 B1 与候选快照并锁定最终版本 Final，再在 96 道独立测试题与 12 道测试探针上执行一次性盲测；随后对全部 35 个版本（B0 至 R35）在开发集、验证集和测试集上生成完整轨迹文件 report/trajectory_full.json，并运行 python3 -B scripts/reproduce_l0.py 校验所有里程碑得分。
```

- **第 4 步（欠拟合/过拟合诊断、双语绘图与 6 页展示级实验报告生成）：**
```text
读取 results/summary.json 与 report/trajectory_full.json，从机器学习误差曲线视角完成拟合状态诊断（分析零变错门禁如何消除测试误差 U 型反弹、第 22 轮 157 次请求处剪刀差从 8.3% 扩至 18.8% 的拐点机制，以及 14 类题目向拟合良好区、表面词过拟合区、规则表达欠拟合区的分化），运行 python3 -B report/build_reports.py 生成全套 7 张低线密度、展示级双语矢量图（fig1..fig7 的 PDF/SVG）并编译中英文 6 页技术报告（report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf 与 report/Chatbot-RSI-v1.0-Report-EN.pdf）。
```

---

## Main Results (`B0 -> B1 -> R22 -> Final`)

All numbers below are stored in [`results/summary.json`](results/summary.json) and [`report/trajectory_full.json`](report/trajectory_full.json), and are recomputed from the committed bot code in seconds by `python3 -B scripts/reproduce_l0.py`.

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
| `followup` | `bot/lanes/followup/` | 7 | 7 | **7 (100%)** | 0 | `+30` | 56 |
| `formatting` | `bot/lanes/formatting/` | 7 | 7 | **7 (100%)** | 0 | `+28` | 52 |
| `reasoning` | `bot/lanes/reasoning/` | 6 | 6 | **6 (100%)** | 0 | `+24` | 47 |
| `answer_routing` | `bot/answer_routing.py` | 6 | 6 | **6 (100%)** | 0 | `+22` | 48 |
| `dialogue_state` | `bot/memory.py`, `bot/lanes/dialogue_state/` | 4 | 4 | **4 (100%)** | 0 | `+18` | 29 |
| `knowledge` | `bot/knowledge.py` | 4 | 3 | **2 (50%)** | 1 (`R06*`) | `+8` | 28 |
| **Total** | **`bot/` (26 files, 2,612 LOC)** | **34** | **33 (97.1%)** | **32 (94.1%)** | **1** | **`+130`** | **`260 / 264`** |

---

## Reproduce (`L0 / L1 / L2`)

Three reproduction levels, from instant CPU verification to full dataset regeneration:

| Level | What it reproduces | Command | Time | Cost |
| :--- | :--- | :--- | :--- | :--- |
| **`L0`** | Verify all 3 benchmark splits (`development`, `validation`, `test`), run the evolved `B0`, `B1`, and `Final` bots on CPU, verify exact match with `results/summary.json`, and regenerate all 7 bilingual report figures | `python3 -B scripts/reproduce_l0.py && python3 -B report/make_figures.py` | ~3 s on CPU | None |
| **`L1`** | Re-run the 34-round multi-agent RSI coding loop from `B0` and evaluate on Validation and Test | See [Reproduction Guide (`docs/reproduction-guide.md`)](docs/reproduction-guide.md) or paste the **One-Shot Prompt** above in PenguinHarness | ~1 hour | 260 `deepseek-flash` requests |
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
| [`report/`](report/) | 6-page presentation-grade bilingual technical reports ([`Chatbot-RSI-v1.0-Report-EN.pdf`](report/Chatbot-RSI-v1.0-Report-EN.pdf), [`Chatbot-RSI-v1.0-Report-ZH-CN.pdf`](report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf)), LaTeX sources (`.tex`), figure generator (`make_figures.py`), PDF builder (`build_reports.py`), and 7 low-density bilingual vector figures (`report/figures/fig1..fig7` in `.pdf` and `.svg`) |
| [`controller/`](controller/) | Multi-agent scheduler (`main.py`), WSL account-isolated launcher (`launch_wsl.py`), Bubblewrap sandbox worker (`worker.py`, `workflow.py`), pre-commit self-check (`self_check.py`), and zero-model fake-chain preflight (`preflight_chain.py`) |
| [`penguin/`](penguin/) & [`prompts/`](prompts/) | PenguinHarness role registrations (`projects.json`, `configure.py`), native RSI skill (`skills/dialogue-autoresearch-rsi/SKILL.md`), and shared system prompt (`prompts/system.md`) |
| [`scripts/reproduce_l0.py`](scripts/reproduce_l0.py) | One-command CPU verification of all benchmark splits and exact `B0 / B1 / Final` score reproduction |
| [`docs/`](docs/) | [Experiment Design](docs/experiment-design.md) · [Benchmark & Metrics](docs/benchmark-and-metrics.md) · [Reproduction Guide](docs/reproduction-guide.md) · [Controller Operations](docs/controller-operations.md) · [Roles & Concurrency](docs/roles-and-concurrency.md) · [PenguinHarness Setup](docs/penguin-setup-and-handoff.md) |

## License

Apache-2.0 ([`LICENSE`](LICENSE)).
