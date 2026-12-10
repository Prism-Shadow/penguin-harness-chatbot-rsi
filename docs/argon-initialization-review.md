# Argon initialization review — historical record

This is an English restatement of the review made before service configuration was completed. It is not a new Argon review or a statement about current runtime health. The original review receipt remains in [argon-initialization-review-receipt.json](argon-initialization-review-receipt.json).

## 1. Clear design choices and confusing boundaries

The review supported comparing B0, B1 and Final on the same test, assigning shared state to one owner and using counterfactual pairs plus simple shortcut strategies to check questions.

It identified three risks in the wording. Mixing the global schedule with developer instructions could make an agent act as controller or search for hidden tests. Describing integration as a shared responsibility could make an agent attempt evaluation itself. Mentioning separate directories without explaining separate accounts could suggest that hidden questions were merely a readable folder nearby.

## 2. Distinguish configuration from execution

The reviewed installation was PenguinHarness v0.2.21, with no `init` subcommand. Projects register agents and models; `agent_state` holds private service state; a workspace is the source checkout for one task. Every task must name an absolute WSL workspace and tell the agent to read its `AGENTS.md`.

At review time, real write/read-denial and interruption probes were still pending. A written design and older experiment evidence were not enough to claim those checks had passed. The required order was data and fake preflight, B0/B1, public iteration, stopped optimization, validation selection, then one final test.

## 3. Requested mechanisms

**Freeze B1 precisely.** Define a startup budget, such as two tasks/16 requests. Freeze the first interface-valid public improvement immediately. Stop if the budget cannot produce B1; do not consume the later iteration budget silently.

**Separate two gates.** Development acceptance checks parent, paths, unique source and zero regression before integration. Independent selection freezes at most three distinct accepted candidates after optimization stops, ranked by public performance. The review's proposed selection details describe that draft, not every later revision.

**Enforce stopping in code.** PenguinHarness will not enforce a cross-session budget because it appears in prose. The external controller must stop dispatch, interrupt active tasks, confirm idle state and record usage before handoff.

**Report separate measurements.** Show single-turn, multi-turn items, complete pairs and open-answer judgment. Compare fixed history with real continuation; record the first error, missing answers, guessing, needless questions and lost constraints. Separate startup, iteration and review costs, plus invalid candidates and development/hidden score gaps.

## 4. Prioritized acceptance checks

| Priority | Requested work | Acceptance evidence |
| --- | --- | --- |
| P0 | Register separate development/evaluation services and bind workspaces | Role readback and minimal echo tasks in the correct checkout |
| P0 | Keep global orchestration out of developer instructions | No hidden paths or instruction to self-integrate in a developer task |
| P1 | Test writes, denied hidden reads and external interruption with fake files | Actual tool responses, stopped session and no leftover process |
| P1 | Implement B1 freeze and top-three selection deterministically | Fake candidates prove deduplication, regression rejection and fixed handoff |
| P2 | Check four shortcut strategies and separate metrics | Purpose-built fake pairs reject last-question/latest-value/always-ask/list-all strategies |

The review approved the direction while requiring these checks. It did not certify chatbot capability or prove the absence of all leakage.
