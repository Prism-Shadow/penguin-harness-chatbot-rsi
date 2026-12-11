# Round 18 | Accepted: passed the development acceptance gate

Problem: The answer routing lane is testing an improvement hypothesis from public failures.

Finding: Newly correct: 4; example development-single-social-004; Still incorrect: 181; example development-single-social-001

Change: Bot files changed: 1. Modules: bot/answer_routing.py. Publish scored source and the round report. The original hypothesis and self-check remain in the candidate commit.

Result: Objective single-turn 20/75 → 20/75; Strict pairs 15/60 → 15/60; Open-content checks 13/45 → 17/45; Live checkpoints 45/45 → 45/45. The candidate met the acceptance gate with no regression on passed items or live checkpoints. Model requests: 8; task duration: 315.87 seconds.

Evidence and metrics: Assigned parent 81eef4ec6df0f199d2d45336321064ee31b63f2988387d6676cd6f070b227aff; submitted commit 295be749275bfa76deb9162b68041ccb7e7b9fc863ff6b025f1fc6080f520a75; Retest parent cb9256d7b0d3273f4facb7c5cc7bd44a5dfbf2528dc4f84784a95da4176ce676; retested candidate 439066a2674b6964de31dca37e667efba1ad649d15e5a19601d078d718f5d43a; candidate source SHA-256 7aa6a62d01c120b496809d61130b7f0702fe20ab9523cd450c15f2395dfa6407; Next parent 439066a2674b6964de31dca37e667efba1ad649d15e5a19601d078d718f5d43a; retained source SHA-256 7aa6a62d01c120b496809d61130b7f0702fe20ab9523cd450c15f2395dfa6407.
