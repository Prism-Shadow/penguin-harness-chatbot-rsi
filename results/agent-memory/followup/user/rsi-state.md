---
name: rsi-state
description: Current run RSI progress, failure mode diagnostics, and regression guardrails for followup
updated_at: 2026-12-10
---

# Clarification and follow-ups (`followup`) — RSI memory for this experiment
- Current skill scores: `single/clarify=5/15, pair/clarify=10/20, pair/reference=6/20, pair/revision=10/20, pair/constraints=8/20` | Accepted rounds: `7/7`
- Failure modes (`failure_modes`): `fact_error=1, detail_missing=48, action_mismatch=11` (`abstain`=missed coverage/refusal, `fact_error`=wrong calculation or context, `detail_missing`=missing required information, `action_mismatch`=answer/clarification mismatch)
- Latest round (R35) decision: `accepted` — followup: consolidate self-checked multi-turn routing band candidate | Change: Update bot/lanes/followup/route_bands.py 
- **Why:** Preserve passing rules, prevent cross-domain template leakage (always respect `label.incompatible` and context boundaries), and avoid repeating rejected patterns or uncommitted timeouts.
- **How to apply:** Read `.local/PLAN.md` and `.local/lane-notes/followup.md`; keep existing passing branches intact and chain `self_check.py && git commit`.
