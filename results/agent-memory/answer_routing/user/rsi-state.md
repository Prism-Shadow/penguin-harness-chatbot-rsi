---
name: rsi-state
description: Current run RSI progress, failure mode diagnostics, and regression guardrails for answer_routing
updated_at: 2026-12-10
---

# Reply composition and fallback (`answer_routing`) — RSI memory for this experiment
- Current skill scores: `single/social=9/15, single/life=8/15, single/writing=13/15` | Accepted rounds: `6/6`
- Failure modes (`failure_modes`): `detail_missing=15` (`abstain`=missed coverage/refusal, `fact_error`=wrong calculation or context, `detail_missing`=missing required information, `action_mismatch`=answer/clarification mismatch)
- Latest round (R32) decision: `accepted` — answer_routing: consolidate self-checked single-turn writing and greeting candidate | Change: Update bot/answer_routing.
- **Why:** Preserve passing rules, prevent cross-domain template leakage (always respect `label.incompatible` and context boundaries), and avoid repeating rejected patterns or uncommitted timeouts.
- **How to apply:** Read `.local/PLAN.md` and `.local/lane-notes/answer_routing.md`; keep existing passing branches intact and chain `self_check.py && git commit`.
