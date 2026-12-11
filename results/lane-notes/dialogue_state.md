# Lane notes: Conversation state (dialogue_state)
- Target module: `bot/memory.py`
- Skills: revision, constraints, reference, combine
- Attempts: 4

## Round 3 — Decision: accepted
- Attempt summary: dialogue_state: implement multi-turn meter difference aggregation and shared bill splitting | Change: Add bot/memory.py scanning user turns history[0::2] and bot/lanes/dialogue_state/combine.py to compute meter deltas, sum multi-turn expenses, and apply per-person bill splitting when requested.

## Round 14 — Decision: accepted
- Attempt summary: dialogue_state: add multi-turn constraint filtering over parallel candidates | Change: Add bot/lanes/dialogue_state/constraints.py scanning user turns to extract mandatory requirements, negative exclusions, and budget caps to select the uniquely matching option.

## Round 24 — Decision: accepted
- Attempt summary: dialogue_state: consolidate self-checked multi-turn aggregation and reference candidate | Change: Update bot/lanes/dialogue_state/combine.py and bot/lanes/dialogue_state/reference.py and consolidate into one candidate commit on the assigned parent.

## Round 34 — Decision: accepted
- Attempt summary: dialogue_state: consolidate self-checked multi-turn revision tracking candidate | Change: Update bot/lanes/dialogue_state/revision.py and consolidate into one candidate commit on the assigned parent.
