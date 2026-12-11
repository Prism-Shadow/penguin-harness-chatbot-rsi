---
name: rsi-state
description: Current run RSI progress, failure mode diagnostics, and regression guardrails for formatting
updated_at: 2026-12-10
---

# Formatting and revision (`formatting`) — RSI memory for this experiment
- Current skill scores: `single/format=14/15, pair/rewrite=12/20` | Accepted rounds: `7/7`
- Failure modes (`failure_modes`): `fact_error=1, detail_missing=8` (`abstain`=missed coverage/refusal, `fact_error`=wrong calculation or context, `detail_missing`=missing required information, `action_mismatch`=answer/clarification mismatch)
- Latest round (R31) decision: `accepted` — formatting: consolidate self-checked structured record transformation candidate | Change: Update bot/lanes/formatting/re
- **Why:** Preserve passing rules, prevent cross-domain template leakage (always respect `label.incompatible` and context boundaries), and avoid repeating rejected patterns or uncommitted timeouts.
- **How to apply:** Read `.local/PLAN.md` and `.local/lane-notes/formatting.md`; keep existing passing branches intact and chain `self_check.py && git commit`.
