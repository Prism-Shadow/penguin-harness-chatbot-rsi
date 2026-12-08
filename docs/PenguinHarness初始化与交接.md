# PenguinHarness 初始化与岗位交接

## 本机要初始化哪些东西

本机验证的是 WSL 中的 PenguinHarness v0.2.21。该版本没有在 Git 仓库运行的 `penguin init` 命令。项目初始化发生在三个地方。

| 位置 | 内容 |
| --- | --- |
| Git 工作区 | 根目录 `AGENTS.md`、实验协议、服务配置脚本。供组织者审查和本地提交 |
| PenguinHarness Project / Agent State | 独立的开发与评测 Project。各席位在服务器的数据根保存提示词和任务上限，由配置脚本登记并回读 |
| Session Workspace | 正式派任务时显式传入的 WSL 绝对路径。开发席读写自己的候选副本，评测席在另一个 Linux 账号。单个席位的 Git 工作目录和长驻 Agent State 是两个对象 |

本机各有一台环回服务。开发服务 `localhost:49736` 的 Project 为 `chatbot_rsi_scratch_dev`，登记六个开发席和公开质量席。独立评测服务 `localhost:49737` 的 Project 为 `chatbot_rsi_scratch_eval`，登记独立评测一席。开发与评测使用各自服务里的本地凭据。六个开发席的职责、权责和依据见[分席说明](分席与并发.md)。控制器统一处理调度、监督和整机合入。

开发基础工作树为 `/var/lib/penguin-permission-lab/optimizer/workspace/chatbot-rsi-scratch`，从本地 Git bundle 导入设计分支。派发正式任务时控制器仍须给每个可并行任务单独工作目录和父版。正式题由评测账号另行封存，在工作区和模型提示词之外。

[CLI 官方文档](https://penguin.ooo/docs/quickstart-cli/) · [Project、Workspace 与 Agent State 官方说明](https://penguin.ooo/docs/concepts/)

## 项目配置入口

[岗位参数](../penguin/projects.json)记录模型、Agent ID、常驻提示词和单任务轮次上限。[配置脚本](../penguin/configure.py)只登记和读回 Project、Agent 与新对话默认值。默认是只读核对模式；传 `--apply` 才创建或更新。这条入口不会建立 Session 或发送 Task。凭据文件由本机组织者显式传入，角色与实际服务 URL 按对应环境选择。

~~~bash
python3 -B penguin/configure.py development \
  --server http://localhost:49736 \
  --token-file "$DEV_HARNESS_TOKEN_FILE" \
  --workspace "$DEV_WORKSPACE"

python3 -B penguin/configure.py evaluation \
  --server http://localhost:49737 \
  --token-file "$EVAL_HARNESS_TOKEN_FILE" \
  --workspace "$EVAL_WORKSPACE"
~~~

本机两个 Project 都已从各自服务里的现有授权配置绑定 Penguin Go。开发代码任务显式指定 `penguin-go/deepseek-flash`，公开质量与独立评测可按工单显式选 `penguin-go/gemini-4-argon`。项目默认 Agent 选只读审阅角色，新对话审批预填 `deny-all`。两个默认项用于避免误给手工新对话开放工具。正式优化的写权限和断网沙盒由控制器创建 Session 时显式指定并在假卷预检中验证。模型服务的调用是服务端代理，候选离线运行和 Agent 工具进程的网络边界需要各自核对。

## 启动前的任务交接

1. 组织者下发 01 和 02 两个工单。数据侧锁定输入、金标、评分器及三份卷指纹。工程侧用假卷验证实际会话：自己工作区能写，另一账号的假卷打不开，候选可装入隔离评测，活跃 Task 到限后能中断并回到 idle。
2. 发布给开发席的输入只包含本轮任务：绝对工作区、父版、席位、允许改的路径、公开题号、预计改善、至少一道可能退步的公开回归题、单任务上限和提交证据。任务首句明确要求读取当前工作区的 `AGENTS.md`。全局流程是控制器和组织者用的说明，开发 Agent 交 commit 后即收束本任务。
3. 控制器从 Tasks 事件记实际模型请求。CLI 的 `penguin run --timeout` 到期是停止等待，任务可能继续。正式停机由控制器停止派单、发中断、轮询到 idle 并记证据。Goal 可表达目标，不能替代跨会话预算。
4. [实验设计](实验设计.md)规定 B0/B1 的提交、后续候选与双层选版。优化会话都结束后，独立账号再评验证候选。测试只在最终代码锁定后开卷。正式结果不会用于当天的公开改码循环。

## 本次核验与下一阶段

本机已完成配置回读和工作区交接。Argon 用已有评测服务做了一次文字审阅。开发 Project 另有专用假卷探针会话，已实测工作区写入、跨账号工具读取拒绝、假候选指纹交接和活跃任务中断。四个正式角色暂无会话。三份正式卷制作、正式控制器接线和候选隔离评分仍待实施。当前配置文件没有赋予正式运行状态。

[假卷预检记录](假卷预检记录.md) · [Argon 审阅](Argon初始化审阅.md) · [审阅回执](Argon初始化审阅回执.json)
