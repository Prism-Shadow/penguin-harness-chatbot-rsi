# Run and archive procedure

The experiment separates two gains: B0 to B1 shows the first implementation; B1 to Final shows later improvement. Keep code, evaluation and history precise enough for another person to check both claims.

## 1. Register before launch

| Owner | Check | Record |
| --- | --- | --- |
| Organizer | Unique run ID, clean starting source, service, model, roles and budget | Source commit, controller fingerprint, data versions and settings |
| Public quality and evaluator | Frozen development, validation, test, probes, checkpoints and judge rubric | Calibration results, file hashes and sealed-set evidence |
| Controller/watchdog | Fake-chain checks and real-account permissions | Workspace write success, denied reads of four sealed files, handoff and interruption evidence |

Data and infrastructure preparation can proceed in parallel; both must pass before coding begins. Current defaults are six lanes, concurrency four, four passes and 256 requests, with eight requests per task. B1 is serial and capped at two tasks/16 requests. Explicitly record any overrides.

Reserve requests before dispatch. Task watchdogs use 300 seconds without events and 900 seconds total. Interrupted sessions must return to `idle`, with requests reconciled. Unknown state blocks handoff. An observer's checkpoint is independent of these limits.

## 2. Let the controller run the development loop

| Stage | Action | Evidence |
| --- | --- | --- |
| B0 | Commit and score the fixed fallback scaffold | Commit, source hash and public answers |
| B1 | Request one small capability at a time; freeze the first qualifying improvement | Candidate/self-check and whole-bot scores |
| Candidate | Supply public failures, guards, parent, allowed files, self-check and lane notes | Atomic candidate and actual self-check |
| Recovery | If needed, locally check and consolidate unfinished work | `salvaged` status and retained drafts |
| Integration | Apply to current source and retest all public protections | Acceptance/rejection, score changes and answers |
| Stop | Reach budget/pass/no-progress limit, or unsafe state | Explicit reason, session state and request accounting |
| Freeze | Select at most three distinct accepted sources after sessions stop | `handoff.json` and fingerprints |

No previously correct protected item may regress. Scoring gains cannot compensate for losing a passed question. State-only changes have the documented narrow neutral-score exception. Frozen questions and scoring stay fixed during a run; discovered ambiguities are recorded for the next version.

To locate a failure, inspect both state and response. In public breakfast pair `development-pair-constraints-001`, one conversation retains a budget, another excludes pork filling. If both receive the same choice, check whether the constraint disappeared from memory or was ignored by the answering module. Only both correct answers pass the pair.

## 3. Keep three levels of evidence

| Record | Written by | Meaning |
| --- | --- | --- |
| Candidate commit | Coding agent, or documented salvage step | Hypothesis, technical change and local self-check |
| `round-XX.json`, `answers-XX.json` | Controller | Whole-bot measurements and decision |
| Public round commit | `Penguin Experiment Controller` | Public summary, plus scored source only when accepted |

Use English titles and five body fields: `Problem:`, `Finding:`, `Change:`, `Result:`, `Evidence and metrics:`. Include parent, submitted candidate, retested candidate and retained hashes. Give passed/total counts, request use, elapsed time and the reason for acceptance or rejection. If a candidate was not scored, say so. Do not infer a cause from a score change without a diagnostic comparison.

For example, a fake candidate improved pairs from 1/3 to 3/3 but reduced a protected single-turn answer from 1/1 to 0/1. Its public decision must say “rejected for regression; continue from the previous source.” It is workflow evidence, not a real chatbot result.

### Public Git history

The controller creates `public-git` on `runs/<run-id>` from the trusted starting source. Raw candidate objects stay in task repositories. Accepted source is integrated in `controller-git` and published as a checked snapshot.

For B0 and accepted rounds, one public commit includes the scored `bot/` tree and round report. The controller verifies exact file contents and executable modes against the scored tree. Rejected, duplicate, invalid and unscored rounds add only reports. Each report is `runs/<run-id>/round-NN.md`; preserve actual round numbers, including gaps.

Publication stages only the report and, when allowed, the bot snapshot. It filters public IDs, counts and hashes. Raw replies, candidate message bodies, session identifiers, internal logs and hidden materials are not copied into this branch. The public repository has no remote configured. Publication to a hosting service is a separate authorized step.

```bash
git -C <run-directory>/public-git log --first-parent --oneline
git -C <run-directory>/public-git show <round-commit>
```

## 4. Independent evaluation and closeout

After optimization stops, the evaluator verifies the handoff. Validation compares B1 with at most three frozen candidates. A candidate must preserve correct baseline items and pass the current pair/family improvement gate described in [experiment design](experiment-design.md). If none qualifies, retain B1. Hidden scores do not return to optimization.

Freeze final code before opening the test. Report B0, B1, `dev_final` and Final on the same questions, with robustness separately. Public live checkpoints must be labeled public. Generate anonymous open-answer comparison packets; report blind results only after judging is actually complete.

The closing report should give version hashes, scores, accepted/rejected rounds, key changes, elapsed time, requests, limitations and the stopping reason. Distinguish observed improvement from guesses about why it happened. Use public examples for public failure analysis. If hidden failures become debugging material, replace that hidden set for the next independent evaluation.

Evaluation creates exclusive stage markers. If it fails halfway, preserve the directory for inspection; do not reopen the same test silently. Final report publication is an organizer action and must follow the user's publication scope. Local `.local/` artifacts are not automatically committed.
