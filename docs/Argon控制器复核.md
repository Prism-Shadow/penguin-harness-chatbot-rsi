### 复核结论：**通过（四项改进均已闭环落实）**

仅针对提供的三个控制器源文件核查，此前提出的四项问题均已在代码层面准确修复：

1. **阶段剩余额度硬约束（`controller/main.py`、`controller/penguin_tasks.py`）**
   - 启动阶段传入 `MAX_BOOTSTRAP_REQUESTS - dispatch.used`，候选迭代阶段传入 `args.requests - dispatch.used`。
   - `Dispatch.run` 在建会话前通过 `turns > min(remaining_phase_requests, self.request_cap - self.used)` 拦截超额工单，避免跨阶段透支或超总预算发单。
2. **工单反馈最小化与防泄漏（`controller/main.py`）**
   - `work_order` 将 `previous` 过滤为 `("decision", "rank", "regressed")` 三个公开字段，剥离了会话路由、内部异常和源码哈希等元数据；错题仅通过 `choose_cases` 截取公开开发集的 `id`、`prompt`、`skill`、`reply[:250]` 与 `reason`。
3. **`abort` / 事件读取异常时的账本落盘与阻断（`controller/penguin_tasks.py`）**
   - `Dispatch.run` 的 `finally` 块分别捕获 `self.abort(route)` 与二次 `self.events(route)` 的 `(Exception, SystemExit)`，标记 `abort_failed` 或 `event_read_failed` 及 `request_count_complete=False`，先将账本刷入 `halted_after_dispatch` 状态并保留 `pending` 会话信息，随后抛出 `RuntimeError` 阻断后续 `handoff.json` 生成与跨账号交接。
4. **封存卷与复测卷双账号权限预检（`controller/launch_wsl.py`）**
   - 启动前遍历 `("validation.json", "validation-robustness.json", "test.json", "test-robustness.json")` 全部四个文件，同时校验 `evaluator` 可读（`test -r`）且 `optimizer` 不可读（返回码严格为 `1`）。

---

### 仍需运行时验证的地方

1. **真实工单从零启动（B0 → B1）与多轮候选迭代的端到端收敛**
   - 此前演练使用假候选与无害回显任务验证了控制流；正式运行时需验证受限沙箱内的 `deepseek-flash` 能否在 `MAX_BOOTSTRAP_REQUESTS = 16`（至多 2 轮）内按五段式中文 commit 规范产出越过公开门槛的 `B1`，并在后续迭代中正确执行只读上下文与模块边界约束。
2. **独立模型盲评（Blind Judge）的衔接与汇总**
   - `evaluate` 阶段仅输出客观指标与匿名盲评材料包，后续单独执行的模型盲评流程需在实际产出盲评包后，验证其输入格式、匿名性与最终计分脚本的衔接。
3. **`halted_after_dispatch` 后的 `recover` 实操恢复路径**
   - 当真实运行触发 `abort_failed` 或进程中断退出后，`launch_wsl.py` 不会自动调用 `main.py recover`；若现场出现会话滞留，需验证以 `optimizer` 账号针对 `dev` 目录执行 `recover` 子命令直至生成 `recovered-idle.json` 的运维闭环。
4. **`workflow.py` 与 `configure.py` 的运行期契约配合**
   - 本次未贴出这两个被引用模块的源码，需在正式运行中确保 `independent_evaluation`、`inspect` 与 `Client` 的超时及异常处理与上述主控逻辑保持一致。
