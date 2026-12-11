---
name: rsi-state
description: Current run RSI progress, failure mode diagnostics, and regression guardrails for knowledge
updated_at: 2026-12-10
---

# Knowledge questions (`knowledge`) — RSI memory for this experiment
- Current skill scores: `single/knowledge=10/15` | Accepted rounds: `2/4`
- Failure modes (`failure_modes`): `detail_missing=5` (`abstain`=missed coverage/refusal, `fact_error`=wrong calculation or context, `detail_missing`=missing required information, `action_mismatch`=answer/clarification mismatch)
- Latest round (R33) decision: `invalid` — knowledge: no candidate commit | Uncommitted workspace changes: bot/knowledge.py
- **Why:** Preserve passing rules, prevent cross-domain template leakage (always respect `label.incompatible` and context boundaries), and avoid repeating rejected patterns or uncommitted timeouts.
- **How to apply:** Read `.local/PLAN.md` and `.local/lane-notes/knowledge.md`; keep existing passing branches intact and chain `self_check.py && git commit`.
