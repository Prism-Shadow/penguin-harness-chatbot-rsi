# Lane notes: Reply composition and fallback (answer_routing)
- Target module: `bot/answer_routing.py`
- Skills: social, life, writing
- Attempts: 6

## Round 4 — Decision: accepted
- Attempt summary: answer_routing: implement empathy, notice drafting, and five-tier confidence routing | Change: Add bot/answer_routing.py returning (score, reply) across five tiers: multi-turn continuation/recall (0.74-0.80), single-turn drafting and physical-task boundaries (0.58-0.62), assistant meta-questions vs. schedules (0.52-0.56), everyday chat/advice (0.35-0.55), and gentle fallback (0.15).

## Round 13 — Decision: accepted
- Attempt summary: answer_routing: consolidate self-checked notice and message drafting candidate | Change: Update bot/answer_routing.py and consolidate into one candidate commit on the assigned parent.

## Round 18 — Decision: accepted
- Attempt summary: answer_routing: consolidate self-checked everyday conversation and empathy candidate | Change: Update bot/answer_routing.py and consolidate into one candidate commit on the assigned parent.

## Round 23 — Decision: accepted
- Attempt summary: answer_routing: add de-lexicalized practical household advice rules at tier 0.60 | Change: Update bot/answer_routing.py with condition-slot matching for everyday household problems while staying below specialist score 1.0.

## Round 28 — Decision: accepted
- Attempt summary: answer_routing: consolidate self-checked social chat and concise reply candidate | Change: Update bot/answer_routing.py and consolidate into one candidate commit on the assigned parent.

## Round 32 — Decision: accepted
- Attempt summary: answer_routing: consolidate self-checked single-turn writing and greeting candidate | Change: Update bot/answer_routing.py and consolidate into one candidate commit on the assigned parent.
