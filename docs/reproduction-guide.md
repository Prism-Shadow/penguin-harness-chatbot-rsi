# Reproduce the development workflow

All three benchmark splits (`development.json`, `validation.json`, `test.json`, and their `-robustness.json` probes), the evolved chatbot milestones (`results/milestones/B0`, `B1`, `results/bot-final`), the 35-snapshot score ledger (`results/`), and the bilingual report sources (`report/`) are included directly in this repository.

- **Level 0 (`L0`, seconds on CPU, zero cost):** Run `python3 -B scripts/reproduce_l0.py` to verify all three benchmark splits and recompute the exact `B0`, `B1`, and `Final` scores on Development, Validation, and Test, or `python3 -B report/make_figures.py` to regenerate all five bilingual report figures.
- **Level 1 (`L1`, ~1 hour, 260 `deepseek-flash` requests):** Re-run the 34-round multi-agent RSI coding loop and independent evaluation from `B0` using the steps below. During a live `L1` run, copy `benchmark/validation*.json` and `benchmark/test*.json` into the evaluator account's `0700` directory (`$EVALUATOR_SEALED_DIR`) and remove them from the optimizer's source checkout (`$OPT_SOURCE`) so coding agents cannot read validation or test items during optimization.
- **Level 2 (`L2`, corpus authoring & blind review):** Scripts and audit records for generating and auditing the three benchmark splits live under `benchmark/authoring/`.

## 1. Environment and accounts

Use Linux or WSL with user namespaces, Python 3.10+, Git, Bubblewrap and `runuser`. The recorded service setup used PenguinHarness v0.2.21. Verify the actual installed version when reproducing. Check Bubblewrap as a normal user:

```bash
bwrap --unshare-all --ro-bind /usr /usr --ro-bind-try /lib /lib --ro-bind-try /lib64 /lib64 /usr/bin/true
```

Create two different non-root accounts: an optimizer and an evaluator. Keep a trusted controller checkout and a separate optimizer-owned checkout at the same source revision. Git must support SHA-256 repositories when using that object format.

Start the development service as the optimizer:

```bash
penguin server --host 127.0.0.1 --port 49736
```

Configure Penguin Go authorization and check that `deepseek-flash` is available. Use the API-token file under the actual `PENGUIN_HOME`; do not paste its contents into commands, docs or Git. Enable the `penguin-bwrap` sandbox. Mask the evaluator home, `/mnt` and `/run/WSL`. Verify that tools can write the assigned workspace but cannot read evaluator files. Model requests are proxied by PenguinHarness; the candidate bot runs separately without network access.

Set these variables to real absolute paths before using the examples:

| Variable | Meaning |
| --- | --- |
| `CONTROL_SOURCE` | Trusted controller checkout |
| `OPT_SOURCE` | Optimizer-owned source checkout at the same revision |
| `OPT_USER`, `EVAL_USER` | Different non-root system accounts |
| `OPT_RUNS` | Existing optimizer-owned run root |
| `EVAL_HOME` | Evaluator home to mask from agent tools |
| `DEV_TOKEN` | Development service token-file path |
| `RSI_TAG` | Tag resolving to the chosen starting commit in both checkouts |

For a published release:

```bash
REPO=https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi.git
RSI_TAG=rsi-swarm-v1
git clone --branch "$RSI_TAG" --single-branch "$REPO" "$CONTROL_SOURCE"
sudo runuser -u "$OPT_USER" -- git clone --branch "$RSI_TAG" --single-branch "$REPO" "$OPT_SOURCE"
cd "$CONTROL_SOURCE"
```

A local-only documentation branch is not fetched by that release-tag command. To run an unpublished revision, transfer that exact revision to both checkouts and register a local tag there. Do not assume an older release tag includes local changes.

## 2. Check before starting

```bash
python3 -B controller/setup_repro_env.py
python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json
python3 -B benchmark/verify_corpus.py
sudo runuser -u "$OPT_USER" -- python3 -B "$OPT_SOURCE/penguin/configure.py" development \
  --server http://localhost:49736 --token-file "$DEV_TOKEN" --workspace "$OPT_SOURCE" --apply

sudo python3 -B controller/launch_wsl.py \
  --optimizer "$OPT_USER" --evaluator "$EVAL_USER" --source "$OPT_SOURCE" --source-tag "$RSI_TAG" \
  --optimizer-root "$OPT_RUNS" --token-file "$DEV_TOKEN" --run-id public-team-01 \
  --preflight /tmp/rsi-preflight.json --parallel 4 --passes 4 --requests 256 \
  --development-only --check-only
```

The fake-chain check makes no model requests. Configuration with `--apply` registers roles and reads them back; it does not issue optimization tasks. The launch check must report `started: false`. It verifies setup without starting a run.

To begin real, billable model tasks, replace **only** `--check-only` with `--start-real`. Keep `--development-only` when no sealed evaluation files are available. Use a unique run ID for each new experiment. Current defaults are shown explicitly so the record is reproducible.

## 3. Inspect progress

```bash
sudo runuser -u "$OPT_USER" -- git -C "$OPT_RUNS/public-team-01/public-git" log --first-parent --stat
sudo runuser -u "$OPT_USER" -- python3 -B "$OPT_SOURCE/controller/main.py" \
  observe --run-dir "$OPT_RUNS/public-team-01"
sudo runuser -u "$OPT_USER" -- python3 -B "$OPT_SOURCE/controller/report_run.py" \
  --run-dir "$OPT_RUNS/public-team-01"
```

Match source hashes, round decisions and score denominators. Record Git revision, service/model version, concurrency, budget, actual requests, elapsed time and answers. Model-generated changes may differ across runs. Failure to deliver B1 is an experimental result, not permission to silently restart under the same ID.

For sealed evaluation, follow the [operations guide](controller-operations.md). Only the evaluator receives hidden materials. Development-only results show performance on public questions.

## 4. Compare scheduling or local self-checks

`compare_dispatch.py` creates one shared B1. Parallel mode compares fixed tasks serially and with three concurrent workers; self-check mode compares matched tasks with and without local public self-check feedback. Keep separate comparisons from competing for model capacity.

```bash
sudo runuser -u "$OPT_USER" -- python3 -B "$OPT_SOURCE/controller/compare_dispatch.py" \
  --source "$OPT_SOURCE" --out "$OPT_RUNS/dispatch-pair-01" \
  --server http://localhost:49736 --token-file "$DEV_TOKEN" \
  --mask-root "$EVAL_HOME" --mode parallel --start-public

sudo runuser -u "$OPT_USER" -- python3 -B "$OPT_SOURCE/controller/compare_dispatch.py" \
  --source "$OPT_SOURCE" --out "$OPT_RUNS/self-check-pair-01" \
  --server http://localhost:49736 --token-file "$DEV_TOKEN" \
  --mask-root "$EVAL_HOME" --mode self-check --passes 2 --start-public
```

Read `comparison.json` and each arm's `handoff.json`. Compare elapsed time, requests, valid-candidate rate, requests per acceptance, protected regressions and all score components. A supplied `--holdout` is optional; a genuinely sealed comparison belongs under evaluator control after both arms freeze. One pair of runs does not establish that a scheduling choice is generally better.
