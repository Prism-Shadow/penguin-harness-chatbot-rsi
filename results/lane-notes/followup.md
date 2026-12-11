# Lane notes: Clarification and follow-ups (followup)
- Target module: `bot/followup.py`
- Skills: clarify, reference, revision, constraints
- Attempts: 7

## Round 5 — Decision: accepted
- Attempt summary: followup: consolidate self-checked multi-turn clarification candidate | Change: Update bot/lanes/followup/clarify.py and consolidate into one candidate commit on the assigned parent.

## Round 10 — Decision: accepted
- Attempt summary: followup: add multi-turn option reference resolution plugin | Change: Add bot/lanes/followup/reference.py guarded by len(history)>=2 and final-turn questions to resolve user-selected parallel options via character bigram overlap.

## Round 15 — Decision: accepted
- Attempt summary: followup: add single-turn missing-parameter clarification plugin | Change: Add bot/lanes/followup/single_clarify.py guarded by len(history)==1 to ask targeted clarification questions for incomplete delegated tasks while ignoring gratitude statements and generic pronouns.

## Round 19 — Decision: accepted
- Attempt summary: followup: add multi-turn numerical and attribute constraint solver | Change: Add bot/lanes/followup/constraints.py guarded by len(history)>=2 to accumulate user-turn constraints and match candidate options.

## Round 25 — Decision: accepted
- Attempt summary: followup: add multi-turn primary/backup plan revision and withdrawal plugin | Change: Add bot/lanes/followup/answer.py guarded by len(history)>=2 to track primary vs. backup choices and late-turn withdrawals across user clauses.

## Round 29 — Decision: accepted
- Attempt summary: followup: add single-turn syntactic slot clarification plugin | Change: Add bot/lanes/followup/single_clarify_slots.py guarded by len(history)==1 to identify missing delivery times, purchase specs, and booking slots.

## Round 35 — Decision: accepted
- Attempt summary: followup: consolidate self-checked multi-turn routing band candidate | Change: Update bot/lanes/followup/route_bands.py and consolidate into one candidate commit on the assigned parent.
