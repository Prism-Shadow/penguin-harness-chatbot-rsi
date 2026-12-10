# Argon controller review — historical record

This English restatement preserves the findings of the original review. It is not a new review of today's revision. See the [original receipt](argon-controller-review-receipt.json) and [follow-up](argon-controller-follow-up.md).

## What had been verified

The fake end-to-end chain scored B0/B1/Final at 0/3, 1/3 and 3/3 pairs, and rejected a candidate that increased the total but lost a protected answer. No formal questions were used.

Candidate inspection required one direct commit on the assigned parent and allowed paths. Source hashes caught duplicate code even with a different commit. Runtime received dialogue text, not labels, and Bubblewrap isolated exported code from the network and Git. Handoff required idle sessions; exclusive stage files prevented repeated validation/test opening. Separate system accounts and local evidence directories supported one-way handoff and traceability.

## Four issues found

| Issue | Why it mattered | Requested fix |
| --- | --- | --- |
| Candidate task received total budget instead of remaining budget | Global protection existed, but the phase argument did not represent remaining allowance | Pass `args.requests - dispatch.used` |
| Entire previous round record was inserted in the next prompt | Exposed unnecessary internal routing/timing metadata and wasted context; hidden labels were not present | Send only needed public decision/score/regression fields |
| An exception from `abort()` could bypass ledger writing | A stuck session could leave request use and state unrecorded | Save accounting and pending-session evidence even when abort/event reading fails |
| Permission preflight checked only `test.json` | A readable validation or robustness file could be missed | Check evaluator-readable and optimizer-unreadable permissions for every sealed file |

These were code-review findings. Normal completion had been checked, but extreme interruption failures and all permission paths still needed explicit coverage. The review distinguished fake-chain control-flow evidence from real-model delivery and independent conversation quality.
