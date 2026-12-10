# Controller launch, observation and recovery

The controller schedules work; PenguinHarness runs the model sessions. The controller checks candidate Git commits, executes exported bot code in a network-isolated sandbox, scores outside that sandbox and publishes filtered round reports.

## Fake-chain preflight

```bash
python3 -B -X utf8 controller/preflight_chain.py --out /tmp/rsi-controller-preflight.json
```

This uses fake questions, programs and temporary Git repositories. Model tasks are simulated. It checks parent/path/commit validation, duplicate sources, concurrent candidate integration, whole-bot regression rejection, local self-check feedback, salvage, memory updates, public history filtering, budgets, interruption failures and evaluation stage locks.

The recorded core fake scores are B0/B1/Final strict pairs **0/3, 1/3, 3/3**, with single-turn scores **0/1, 1/1, 1/1**. A candidate gaining pairs but losing the single-turn guard is rejected. These are plumbing checks, not chatbot capability results.

To inspect actual fake public commits:

```bash
python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json \
  --emit-public-history /tmp/rsi-fake-history.bundle
git clone -b runs/fake-publication /tmp/rsi-fake-history.bundle /tmp/rsi-fake-history
git -C /tmp/rsi-fake-history log --first-parent --oneline
```

Use fresh output directories. A fake-chain receipt is tied to the controller fingerprint. After changing controller files or task prompts, generate a new receipt.

## Launch with sealed evaluation

Use two clean checkouts of the same starting commit and tag: one trusted controller copy, one optimizer-owned source copy. A tag can point to a commit on a non-main branch. Run the launcher from the trusted checkout. It switches to different non-root accounts for optimization and evaluation.

Prepare account-owned run roots, development service credentials, the sealed directory and a current preflight receipt. Replace variables with real absolute paths:

```bash
sudo python3 -B "$CONTROLLER_CHECKOUT/controller/launch_wsl.py" \
  --optimizer "$OPT_USER" --evaluator "$EVAL_USER" \
  --source "$OPTIMIZER_CHECKOUT" --source-tag "$RSI_TAG" --run-id "$RUN_ID" \
  --optimizer-root "$OPTIMIZER_RUNS" --evaluation-root "$EVALUATOR_RUNS" \
  --token-file "$OPTIMIZER_HARNESS_TOKEN_FILE" --sealed "$EVALUATOR_SEALED_DIR" \
  --preflight "$PREFLIGHT_RECEIPT" \
  --task-stall-seconds 300 --task-hard-seconds 900 \
  --parallel 4 --passes 4 --requests 256 --check-only
```

The read-only check must return `started: false`. It checks source versions, receipt, ownership and all four sealed files. The evaluator calculates fingerprints; the optimizer must not be able to read the files. To run real model tasks, replace `--check-only` with `--start-real` after the checks pass. Without sealed files, use the [development-only guide](reproduction-guide.md).

B1 has at most two tasks/16 requests. Later tasks follow the six-lane scheduler. Candidates share a parent within each batch, but integration and whole-bot scoring are sequential. Stops include insufficient request reservation, pass limits, no qualifying score progress and unresolved session/accounting failures. An observation time does not extend or shorten these rules.

## Observe without changing the run

```bash
sudo runuser -u "$OPT_USER" -- python3 -B "$CONTROLLER_CHECKOUT/controller/main.py" \
  observe --run-dir "$OPTIMIZER_RUNS/$RUN_ID"
```

| Question | Record |
| --- | --- |
| Is a task active? | PenguinHarness sessions and `dispatch.json` |
| What code and score are retained? | `observe` and the latest committed public snapshot |
| Why was a round accepted/rejected? | `public-git` history and `round-NN.json` |
| What did the bot actually answer? | Local `answers-NN.json` |
| Which version won independent selection? | Evaluator's `final-lock.json` |
| What are final test results? | Evaluator's `test-summary.json` and completed blind judgments |

Active reservations are not settled request counts. Reconcile them after tasks end. Fewer visible requests may mean evaluation, an idle interval or a recorded stop; inspect state instead of assuming the model is still working.

## Recovery

`main.py recover` checks and cleans up recorded sessions; it does not itself mean the experiment resumed. Current `optimize --resume` and `launch_wsl.py --resume` support continuation from persisted rounds. Use them only under the run's registered recovery policy, after checking session state and accounting. Record an interruption and any continuation honestly. A fresh experiment needs a fresh run ID. Exclusive evaluation markers prevent silently rerunning a test in the same directory.

## Public and private artifacts

`.local/` is ignored and stores reports, raw outputs, temporary bundles and work copies. Never force-add the directory. Keep secrets and hidden answer sheets under their owner accounts. The automatic public branch includes only approved bot snapshots and structured public reports; it has no remote and does not push itself.

The historical [initial controller review](argon-controller-review.md) and [follow-up](argon-controller-follow-up.md) document four repaired issues. They are not a substitute for running the current preflight in the actual environment.
