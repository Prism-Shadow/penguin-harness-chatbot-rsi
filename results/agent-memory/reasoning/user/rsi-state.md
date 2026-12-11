---
name: rsi-state
description: Current run RSI progress, failure mode diagnostics, and regression guardrails for reasoning
updated_at: 2026-12-10
---

# Material and calculations (`reasoning`) — RSI memory for this experiment
- Current skill scores: `single/material=8/15, single/math=3/15, pair/combine=14/20` | Accepted rounds: `6/6`
- Failure modes (`failure_modes`): `fact_error=2, detail_missing=22, action_mismatch=2` (`abstain`=missed coverage/refusal, `fact_error`=wrong calculation or context, `detail_missing`=missing required information, `action_mismatch`=answer/clarification mismatch)
- Latest round (R30) decision: `accepted` — reasoning: add multi-turn duration summation and voucher-offset calculation plugin | Change: Add bot/lanes/reasoning/sum
- **Why:** Preserve passing rules, prevent cross-domain template leakage (always respect `label.incompatible` and context boundaries), and avoid repeating rejected patterns or uncommitted timeouts.
- **How to apply:** Read `.local/PLAN.md` and `.local/lane-notes/reasoning.md`; keep existing passing branches intact and chain `self_check.py && git commit`.
