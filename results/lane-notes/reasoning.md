# Lane notes: Material and calculations (reasoning)
- Target module: `bot/reasoning.py`
- Skills: material, math, combine
- Attempts: 6

## Round 7 — Decision: accepted
- Attempt summary: reasoning: consolidate self-checked arithmetic and material candidate | Change: Update bot/lanes/reasoning/math.py and consolidate into one candidate commit on the assigned parent.

## Round 11 — Decision: accepted
- Attempt summary: reasoning: consolidate self-checked material extraction and math candidate | Change: Update bot/lanes/reasoning/material.py and bot/lanes/reasoning/math.py and consolidate into one candidate commit on the assigned parent.

## Round 16 — Decision: accepted
- Attempt summary: reasoning: add multi-turn unit-conversion and itemized total calculation plugin | Change: Add bot/lanes/reasoning/combine.py guarded by len(history)>=2 and final-turn questions to aggregate multi-turn quantities, unit prices, and conversion rates across user turns.

## Round 20 — Decision: accepted
- Attempt summary: reasoning: consolidate self-checked multi-step arithmetic candidate | Change: Update bot/lanes/reasoning/math.py and consolidate into one candidate commit on the assigned parent.

## Round 26 — Decision: accepted
- Attempt summary: reasoning: consolidate self-checked clause-level material reading candidate | Change: Update bot/lanes/reasoning/clauses.py and consolidate into one candidate commit on the assigned parent.

## Round 30 — Decision: accepted
- Attempt summary: reasoning: add multi-turn duration summation and voucher-offset calculation plugin | Change: Add bot/lanes/reasoning/sums.py guarded by len(history)>=2 to sum multi-segment durations and compute net totals after capped voucher deductions.
