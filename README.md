# 从零迭代的中文 Python 对话机器人

PenguinHarness 调度 DeepSeek-flash，从只会给兜底答复的 B0 起步，先交付 B1，再按能力分席自动改进。运行中的机器人只用 Python 标准库。控制器用公开开发卷裁决每次改动，优化结束后才由独立账号检验新题。

## 从哪一步开始

1. **复刻调度链路。** 在 Linux 或 WSL 安装 Python 3.10+、Git 和 Bubblewrap，可先运行 `python3 -B controller/setup_repro_env.py` 一键核验本地环境与公开题卷 SHA-256。再运行 `python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json`，无模型调用即可完整核验候选交接、三步闭环工单、全量已过保护题提交前公开自测（含 `missing_must`、`module_error`、`uncalled_helpers`、`memory_active` 四维诊断）、轮末自动自测挽救（`salvage_candidate`）、单模块运行时异常隔离、对话状态席零退步破冰合入、跨轮席位黑板 `.local/lane-notes/<role>.md` 与完整未提交草稿 `.local/drafts/<module>.py`、专属子目录 `bot/lanes/<role>/`、可选置信度仲裁、跨席抢答记录、并行合入、静态汇总报告及独立开卷门槛。
2. **从零派出自己的 Agent。** 按[公开复刻指南](docs/公开复刻指南.md)启动 PenguinHarness、登记开发席、复验权限，运行公开开发模式（可通过 `--passes` 与 `--requests` 配置多圈长程巡检）或 `compare_dispatch.py` 对照实验（支持 `--mode parallel` 并发对照与 `--mode self-check` 提交前公开自测对照）。公开卷和评分器随仓库交付，足以复刻 B0、B1 和开发迭代过程。
3. **核对一轮与生成静态汇总报告。** 从运行目录的 `public-git` 看 Agent 的原交提交、控制器复测版本、分数及采纳决定，或运行 `python3 -B controller/report_run.py --run-dir <运行目录>`（及 `--compare-dir <对照目录>`）一键导出逐轮得分演化表（Trajectory）与各席位采纳/回退漏斗表（Lane Funnel）。正式测试题由独立评测方封存，公开开发结果只能说明程序在开发题上的表现。

## 公开实验材料

| 材料 | 用途 |
| --- | --- |
| [共同工单](prompts/system.md) · [六席职责和机器配置](penguin/projects.json) | 实际交给 Agent 的职责、权限和提交规则 |
| [分席与并发的实验依据](docs/分席与并发.md) | 能力覆盖、并发对照及结果适用范围 |
| [中文对话 Benchmark 和判分方法](docs/中文对话数据与评分.md) | 三卷用途、知识问答、多轮配对和自然度盲评 |
| [运行与公开 Git 归档](docs/实验运行与归档SOP.md) · [启动及观察命令](docs/控制器启动与复验.md) | 记录、预算、隔离、恢复和终局验收 |

本实验借鉴 PyBot 的共同任务说明、能力分席、共享记忆和整机回归门槛。这里用控制器的固定合入顺序与逐轮 Git 记录协调小团队。原项目的大规模结果与本项目的实验分别解读。[PyBot 实验报告](https://huggingfaceswarms-scaling-swarms.hf.space/?__theme=system)
