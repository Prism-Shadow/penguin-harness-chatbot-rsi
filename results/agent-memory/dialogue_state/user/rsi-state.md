---
name: rsi-state
description: Current run RSI progress, failure mode diagnostics, and regression guardrails for dialogue_state
updated_at: 2026-12-10
---

# Conversation state (`dialogue_state`) — RSI memory for this experiment
- Current skill scores: `pair/revision=10/20, pair/constraints=8/20, pair/reference=6/20, pair/combine=14/20` | Accepted rounds: `4/4`
- Failure modes (`failure_modes`): `fact_error=1, detail_missing=45` (`abstain`=missed coverage/refusal, `fact_error`=wrong calculation or context, `detail_missing`=missing required information, `action_mismatch`=answer/clarification mismatch)
- Latest round (R34) decision: `accepted` — dialogue_state: consolidate self-checked multi-turn revision tracking candidate | Change: Update bot/lanes/dialogue_stat
- **Why:** Preserve passing rules, prevent cross-domain template leakage (always respect `label.incompatible` and context boundaries), and avoid repeating rejected patterns or uncommitted timeouts.
- **How to apply:** Read `.local/PLAN.md` and `.local/lane-notes/dialogue_state.md`; keep existing passing branches intact and chain `self_check.py && git commit`.
- **Lane reflection (`agent_reflection`):** - 坑：`_REQ_RE` 会把「绝对不能含花生」吃成「能含花生」，反词拼接出「花生且饮品温热」，需按情感动词剥离并切并列连词；候选尾段要截断到句读，否则把末轮问句带进描述。; - 结果：self_check 目标 4/4、对 2/2、保护 0 退步、98/98 守卫通过；提交 81eef4e（amend 自 1f9d435）。
