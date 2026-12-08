# 从零迭代的中文 Python 对话机器人

PenguinHarness 调度 DeepSeek-flash，从只会给兜底答复的 B0 起步，先交付 B1，再按能力分席自动改进。运行中的机器人只用 Python 标准库。控制器用公开开发卷裁决每次改动，优化结束后才由独立账号检验新题。

## 从哪一步开始

1. **复刻调度链路。** 在 Linux 或 WSL 安装 Python 3.10+、Git 和 Bubblewrap。运行 `python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json`，可无模型调用检查候选、提交前公开自测、跨席抢答记录、同席位回退反馈、并行合入及独立开卷门槛。
2. **从零派出自己的 Agent。** 按[公开复刻指南](docs/公开复刻指南.md)启动 PenguinHarness、登记开发席、复验权限，运行公开开发模式或 `compare_dispatch.py` 对照实验（支持 `--mode parallel` 并发对照与 `--mode self-check` 提交前公开自测对照）。公开卷和评分器随仓库交付，足以复刻 B0、B1 和开发迭代过程。
3. **核对一轮。** 从运行目录的 `public-git` 看 Agent 的原交提交、控制器复测版本、分数及采纳决定。正式测试题由独立评测方封存，公开开发结果只能说明程序在开发题上的表现。

## 公开实验材料

| 材料 | 用途 |
| --- | --- |
| [共同工单](prompts/system.md) · [六席职责和机器配置](penguin/projects.json) | 实际交给 Agent 的职责、权限和提交规则 |
| [分席与并发的实验依据](docs/分席与并发.md) | 能力覆盖、并发对照及结果适用范围 |
| [中文对话 Benchmark 和判分方法](docs/中文对话数据与评分.md) | 三卷用途、知识问答、多轮配对和自然度盲评 |
| [运行与公开 Git 归档](docs/实验运行与归档SOP.md) · [启动及观察命令](docs/控制器启动与复验.md) | 记录、预算、隔离、恢复和终局验收 |

本实验借鉴 PyBot 的共同任务说明、能力分席、共享记忆和整机回归门槛。这里用控制器的固定合入顺序与逐轮 Git 记录协调小团队。原项目的大规模结果与本项目的实验分别解读。[PyBot 实验报告](https://huggingfaceswarms-scaling-swarms.hf.space/?__theme=system)
