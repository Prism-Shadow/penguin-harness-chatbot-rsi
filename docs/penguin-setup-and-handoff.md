# PenguinHarness setup and task handoff

## Three separate locations

The recorded setup used PenguinHarness v0.2.21 in WSL. It did not have a repository-level `penguin init` command. Verify your installed version rather than assuming every release has the same CLI.

| Location | Purpose |
| --- | --- |
| Git checkout | `AGENTS.md`, experiment documents and scripts |
| Project and agent state | Registered roles, model choices, native skills and persistent agent memory |
| Session workspace | Absolute path to a task's independent source checkout |

A project is not a workspace. Persistent agent state is not the source tree. Each task must explicitly receive its workspace path and read that workspace's `AGENTS.md`.

The recorded development service is `localhost:49736`, project `chatbot_rsi_scratch_dev`, with six coding lanes and a public reviewer. Evaluation uses `localhost:49737`, project `chatbot_rsi_scratch_eval`, under a different Linux account. Local workspace paths are installation details, not requirements for another machine.

## Register and read back configuration

[projects.json](../penguin/projects.json) contains role IDs, models, instructions and task limits. [configure.py](../penguin/configure.py) reads configuration by default. `--apply` creates or updates it and installs the native skill. It does not create a Session or dispatch a Task.

```bash
python3 -B penguin/configure.py development \
  --server http://localhost:49736 \
  --token-file "$DEV_HARNESS_TOKEN_FILE" --workspace "$DEV_WORKSPACE"

python3 -B penguin/configure.py evaluation \
  --server http://localhost:49737 \
  --token-file "$EVAL_HARNESS_TOKEN_FILE" --workspace "$EVAL_WORKSPACE"
```

Use real absolute paths. Add `--apply` only when registering or updating. Provider credentials must already be configured in the corresponding service. Coding roles use `penguin-go/deepseek-flash`; review roles can use `penguin-go/gemini-4-argon` when available.

The default manually created conversation uses a review role and `deny-all` approval setting. Formal development sessions explicitly receive workspace write permissions and sandbox settings from the controller. Verify those actual permissions with fake data; a read-only default alone does not establish isolation.

## Handoff rules

1. Freeze data, labels, scoring and fingerprints. In parallel, verify workspace writes, denied reads across accounts, candidate handoff and active-task interruption with fake materials.
2. Give developers only their current work order: workspace, parent, role, allowed files, public failures, expected change, possible regressions and request limit. Do not ask them to act as the evaluator or advance the global schedule.
3. Count actual service request events. A CLI wait timeout may leave a task running. The controller must interrupt, poll for `idle` and reconcile usage before considering the session stopped.
4. After optimization ends, send frozen candidates to independent validation. Lock the final version before testing. Neither hidden questions nor scores feed the development loop.

The [initial review](argon-initialization-review.md) and [fake-data record](fake-data-preflight.md) describe early checks, not a current runtime health certificate. Repeat launch preflight against the revision and environment you will actually use.
