# Autoresearch & RSI persistent plan (PLAN.md)

## 1. Capability and dialogue-health progress
- Passed questions (`total_passed`): `130/240` | Required points (`keypoints`): `233/388`
- Multi-turn (`multi_turn`): complete pairs `29/60` · partial pairs `31/60` · items `60/120`
- Objective tasks (`knowledge_task`): `40/75` | Everyday tasks (`everyday`): `30/45`
- Dialogue health: `abstain=0/240` · `over_clarify=2/240` · `fact_error=4/240`

## 2. Lane skill progress and iteration plan
- **Conversation state (`dialogue_state`)**: accepted `4/4` rounds | `pair/revision: 10/20` · `pair/constraints: 8/20` · `pair/reference: 6/20` · `pair/combine: 14/20` | Failure diagnostics: `fact_error=1, detail_missing=45` | Latest state: Round 34 `accepted`: dialogue_state: consolidate self-checked multi-turn revision tracking candidate | Change: 
- **Reply composition and fallback (`answer_routing`)**: accepted `6/6` rounds | `single/social: 9/15` · `single/life: 8/15` · `single/writing: 13/15` | Failure diagnostics: `detail_missing=15` | Latest state: Round 32 `accepted`: answer_routing: consolidate self-checked single-turn writing and greeting candidate | Chan
- **Clarification and follow-ups (`followup`)**: accepted `7/7` rounds | `single/clarify: 5/15` · `pair/clarify: 10/20` · `pair/reference: 6/20` · `pair/revision: 10/20` · `pair/constraints: 8/20` | Failure diagnostics: `fact_error=1, detail_missing=48, action_mismatch=11` | Latest state: Round 35 `accepted`: followup: consolidate self-checked multi-turn routing band candidate | Change: Update bot/
- **Knowledge questions (`knowledge`)**: accepted `2/4` rounds | `single/knowledge: 10/15` | Failure diagnostics: `detail_missing=5` | Latest state: Round 33 `invalid`: knowledge: no candidate commit | Uncommitted workspace changes: bot/knowledge.py
- **Material and calculations (`reasoning`)**: accepted `6/6` rounds | `single/material: 8/15` · `single/math: 3/15` · `pair/combine: 14/20` | Failure diagnostics: `fact_error=2, detail_missing=22, action_mismatch=2` | Latest state: Round 30 `accepted`: reasoning: add multi-turn duration summation and voucher-offset calculation plugin | Chang
- **Formatting and revision (`formatting`)**: accepted `7/7` rounds | `single/format: 14/15` · `pair/rewrite: 12/20` | Failure diagnostics: `fact_error=1, detail_missing=8` | Latest state: Round 31 `accepted`: formatting: consolidate self-checked structured record transformation candidate | Change: 
