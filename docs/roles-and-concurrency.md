# Roles, shared memory and concurrency

## Ownership follows dependencies

Six roles divide the work by capability. This original coverage table counts each of the 240 main development inputs once; dynamic work orders can share a relevant example across roles.

| Lane | Responsibility | Inputs in the original allocation | Writable entrypoint |
| --- | --- | ---: | --- |
| `dialogue_state` | Confirmations, withdrawals and constraints | 40 | `bot/memory.py` |
| `answer_routing` | Everyday responses, advice and drafting | 45 | `bot/answer_routing.py` |
| `followup` | Missing information and references | 55 | `bot/followup.py` |
| `knowledge` | Stable facts and word usage | 15 | `bot/knowledge.py` |
| `reasoning` | Supplied material, arithmetic and combined facts | 50 | `bot/reasoning.py` |
| `formatting` | Requested formats and revisions | 35 | `bot/formatting.py` |

Each lane also owns `bot/lanes/<role>/`. Confirmations and constraints share one state owner to avoid conflicting updates. Other lanes consume that state. The number of roles describes ownership; concurrency describes how many tasks run together. They are different choices.

## Shared memory and answer selection

`observe(history)` rebuilds shared state from the conversation. The scaffold supplies `turns`, `user_turns`, `topic` and `facts`. User facts come from even-indexed entries, `history[0::2]`; assistant replies must not be counted again as user statements. State plugins may provide `observe` or `analyze`; their results are stored under `facts`.

Answer modules implement `answer(history, memory)`. They return a nonempty string (score 1.0), `(score, reply)`, a score/reply dictionary, or `None`. The highest score wins. Ties follow the fixed order in [starter_bot.py](../controller/starter_bot.py), including the special state-plugin priority. These scores are routing priorities, not calibrated probabilities of correctness.

The bot catches individual module exceptions, records `last_error` and lets other modules answer. Evaluation records the chosen module and whether memory was active. `intercepted` records cases where a different module takes over a previously correct answer and makes it wrong. This distinguishes a routing problem from a module breaking its own behavior.

A state-only improvement may not immediately raise answer scores. A narrow acceptance exception permits an active, changed memory implementation with no regression at an unchanged rank. Repeated neutral changes at the same rank do not keep passing that exception.

## Current scheduling

Current defaults are four concurrent tasks, four passes and 256 requests. Each task has an eight-request limit; B1 has two tasks and 16 requests in total. State tasks are separated where needed. Multi-skill roles can receive additional slots. Skill selection favors less-tried skills and separates single-turn clarification from paired clarification.

Candidates in a batch share a parent. After all finish, the controller applies each to the current retained code and retests the whole bot sequentially. A candidate that works alone can therefore still be rejected after another candidate is integrated.

More concurrency can reduce waiting, but cannot guarantee more accepted improvements. Limits include model capacity, slow tasks, invalid commits, dependency conflicts and sequential evaluation. Measure total time including evaluation, requests, valid candidates, accepted changes and regressions.

## Earlier evidence behind the design

The following is historical evidence, not a benchmark of the current controller. The first launch used two tasks of eight requests but produced no candidate. The first serial/parallel comparison used 24 requests per arm, took 74.41 versus 45.83 seconds and produced no candidate in either arm. Logs showed time spent reading material rather than delivering code.

After reducing workspace scope and putting self-check plus commit in the same tool call, a second comparison used controller `22fc93b` and shared B1 `add07ba0619e`. B1 took six requests and scored 1/75 objective single-turn questions.

| Condition | Time | Requests | Valid/accepted | Objective single | Open content | Strict pairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Shared B1 | — | — | — | 1/75 | 0/16 | 0/60 |
| Serial | 493.13 s | 22/24 | 2/2 | 3/75 | 2/16 | 0/60 |
| Three concurrent | 162.20 s | 24/24 | 0/0 | 1/75 | 0/16 | 0/60 |

Serial ran first. This supported a serial default at that revision, but did not prove serial execution is generally better. Later code changed delivery and scheduling and now defaults to four concurrent tasks. Do not use this older comparison as proof for the newer default. Compare current settings with equal starting code, task sequence and request budgets, reverse run order and repeat trials.

## Feedback carried between tasks

- `.local/self_check.py` checks selected public targets and all previously passed public guards. Diagnostics include missing required points, conflicts, module errors, unused helpers and memory activity.
- `lane-notes/<role>.md` records attempts, regressions and routing interference. `.local/drafts/` preserves unfinished source for a later task.
- `salvage_candidate` can consolidate uncommitted or multiple-commit work after local checks pass. It preserves drafts when recovery fails. Report these controller-assisted submissions separately.
- PenguinHarness injects lane user memory through `MEMORY.md` and `rsi-state.md`. The controller updates plans and `results.tsv` after decisions. Native skills start from the seed and collect in-run patterns; a new from-scratch run resets its starting state.
- `--resume` supports recorded recovery. The watchdog schedule is an optional operations tool, not permission to change experiment rules or silently extend a budget.

These mechanisms make delivery easier; their benefit still requires matched comparisons. The [reproduction guide](reproduction-guide.md) includes self-check and scheduling comparisons. Open-content gains remain separate from independent judgments of naturalness.
