### 审查结论（高中生易懂版）

这套控制器整体设计很扎实：**用假题演练通过了端到端测试（B0 配对 0/3、B1 配对 1/3、最终版 3/3，且成功拦截了“总分涨了但丢了旧保护题”的退化方案），完全没有动用正式试卷**。

针对重点关注项的核查结论：
1. **父版与重复提交**：`inspect` 强制候选必须是指定父提交（parent）的直接单步提交，且只改允许的 `bot/` 子目录；`Development.decide` 用文件内容哈希（`source`）去重，相同代码换个 commit 也会被识别为 `duplicate` 拦下。
2. **候选执行只见对话**：`execute` 把题目的 `history + [prompt]` 或 `users` 抽出传给沙盒，不传 `label`（标准答案）和评分规则；`bwrap` 只读挂载导出的纯 `bot/` 代码，隔离网络、环境变量和 `.git`。
3. **验证只在优化停止后、最终测试防重复**：`frozen_handoff` 要求所有会话 `idle` 才生成带哈希的冻结交接包；`independent_evaluation` 用 `once=True`（底层 `open("xb")` 独占创建）先后锁死 `validation-started.json`、`final-lock.json`、`test-started.json` 和 `test-summary.json`，断电或重跑都无法二次刷分。
4. **跨账号交接不向优化者泄露标签**：`launch_wsl.py` 用 `runuser` 隔离优化账号（`penguinlabopt`）和评测账号（`helian`），单向把 `handoff.json` 传进权限为 `0700` 的评测目录，并在启动前校验优化账号无法读取 `test.json`。
5. **B0/B1/最终版汇报与 `.local` 证据管理**：评测阶段对 `B0`、`B1`、`final` 统一跑分并落盘完整答卷、裁判选票和汇总表；各轮工单、落选原因、API 账本均原子写入各自的独立运行目录（如 `.local` 下的实验目录）。

---

### 关键风险（共 4 条）

#### 风险 1：候选开发期请求预算传参未扣已用额度，单阶段可能多发起预期外的会话
* **触发**：在 `controller/main.py` 的 `optimize` 函数进入候选迭代循环（第 136 行）时，调用 `candidate_task(..., args.requests)` 传入的是总预算 `args.requests`，而不是剩余预算 `args.requests - dispatch.used`（对比 Bootstrap 阶段第 120 行传的是 `MAX_BOOTSTRAP_REQUESTS - dispatch.used`）。
* **实际影响**：虽然 `Dispatch.run` 内部有 `self.request_cap - self.used` 兜底不会突破全场总上限，但如果未来给候选阶段单独设配额，或者依赖 `remaining_phase_requests` 控制单阶段开销，这个参数实际上没有起到阶段剩余预算的限制作用。
* **建议最小修改**：将 `controller/main.py` 第 136 行末尾的 `args.requests` 改为 `args.requests - dispatch.used`。
* **哪些已验证**：代码静态审阅已确认两处传参不一致；假题预检（`preflight_chain.py`）未覆盖 `Dispatch` 会话预算分支，属于未在预检中验证的路径。

#### 风险 2：将上一轮完整 `record` 原样拼入工单提示词，暴露内部会话路径与耗时细节
* **触发**：`controller/main.py` 第 124、140 行令 `last = record`，下一轮 `work_order` 直接把整个 `previous`（即 `record`）用 `json.dumps` 塞进给模型的提示词里。
* **实际影响**：虽然 `record` 里没有隐藏测试集标签，但包含了控制器内部会话路由 ID（`/api/sessions/...`）、精确耗时、完整 commit ID 等内部调度元数据，既浪费提示词上下文，也增加了模型针对控制器规则“刷格式”的提示面。
* **建议最小修改**：在 `work_order` 或更新 `last` 时只保留模型需要知道的摘要字段，例如：`last = {"decision": record["decision"], "rank": record.get("rank"), "regressed": record.get("regressed")}`。
* **哪些已验证**：代码审阅已确认 `record` 字段不含隐藏答案标签，不会造成考题泄密。

#### 风险 3：真实会话超时或超步数中断（`abort`）若遇服务端卡死，异常会跳过账本落盘
* **触发**：在 `controller/penguin_tasks.py` 的 `Dispatch.run` 中，`finally` 块先执行 `self.abort(route)`，再去统计 `request_count`、追加 `self.records` 和调用 `self.flush("idle")`。如果服务端的会话在 20 秒内没有回到 `idle`，`abort()` 会直接抛出 `RuntimeError`。
* **实际影响**：一旦 `abort()` 抛错退出，`finally` 后半段记录本次消耗请求数（`self.used += request_count`）和更新 `dispatch.json` 账本为结束状态的代码就会被跳过，导致本地 `.local` 证据目录里的 `dispatch.json` 停留在 `dispatch` 状态且漏记该轮已发生的模型请求数。
* **建议最小修改**：在 `finally` 中用 `try ... finally` 包裹 `self.abort(route)`，确保无论 `abort` 是否超时抛错，`request_count` 统计、`self.records.append` 和 `self.flush` 都能可靠落盘（若 abort 失败可将状态刷为 `"abort_failed"`）。
* **哪些已验证**：正常 `task_end`、预检拦截和 `recover` 手动清理逻辑已通过代码审阅确认闭环；真实会话超时强行中断的极端异常分支尚未在预检中验证。

#### 风险 4：跨账号权限检查仅验证了 `test.json` 不可读，未同样检查 `validation.json` 与 `test-robustness.json`
* **触发**：`controller/launch_wsl.py` 第 61 行只对 `args.sealed / "test.json"` 执行了 `runuser -u penguinlabopt -- test -r` 的不可读检查。
* **实际影响**：如果操作员修改文件权限时只锁了 `test.json`，而漏锁了同目录的 `validation.json` 或 `test-robustness.json`，启动检查不会报错（尽管优化期沙盒无外网且限制了挂载路径，但防御纵深不如三份文件一起检查严密）。
* **建议最小修改**：在 `launch_wsl.py` 中用一个小循环同时检查 `("validation.json", "test.json", "test-robustness.json")`：评测账号均可读，且优化账号返回值均为 `1`。
* **哪些已验证**：假题演练已验证 `validation` 与 `test` 的 SHA-256 指纹锁、单向交接以及 `bwrap` 运行时仅挂载 `/runtime`（只含 `bot/`），候选代码在运行时无法触及外部路径。
