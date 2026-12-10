# Fake-data preflight evidence

This record describes early protocol and service probes. Fake scores establish that a workflow can execute; they do not measure a real chatbot. Run current preflight again before a new experiment.

## Local protocol exercise

`python -B -X utf8 benchmark/protocol_smoke.py` used synthetic records with scenario IDs, skills and turn counts, not a formal dialogue corpus.

| Check | Recorded result |
| --- | --- |
| Split quotas and skill/turn allocation | 240/96/96 passed |
| Same scenario in two splits | Rejected |
| Final-question-only, latest-value, always-ask and list-all strategies | Rejected on their purpose-built pairs |
| Validation handoff | Active optimization, duplicates, more than three candidates, unregistered candidates and changed validation fingerprints were blocked |
| Selection | Severe regressions and insufficient pair gains were rejected; no qualifying candidate meant retaining B1 |
| Final test | Unlocked final code, mismatched source and repeat opening were rejected; one valid handoff passed |

## Real PenguinHarness probes using fake files

A dedicated WSL test agent used Penguin Go DeepSeek Flash. Formal questions and bot development were not involved.

| Check | Recorded result |
| --- | --- |
| Tool permissions | Workspace output succeeded; one attempted read of evaluator-owned fake data was denied; its canary did not appear in the trace |
| Handoff | Evaluator read the same JSON with SHA-256 `a1c245933915065aadd0ca1b410e9152ee9752f9425f5b4b8abad43b0b128426` |
| Interruption | After two seconds, controller interruption returned HTTP 202; trace contained `abort` and session returned to `idle` |
| Cost | Successful retry used four model requests; the first attempt used one and stopped because an event lacked `type`; handling was corrected |

[penguin/preflight.py](../penguin/preflight.py) is the service-probe entrypoint. It makes real model requests using fake work orders. Supply the actual service, token-file path, dedicated workspace and evaluator-owned fake file. Verify the copied handoff hash as the evaluator. This probe did not execute a candidate bot.

Real-language calibration must additionally check valid synonyms, contradictions, clarification and distraction. Passing fake data alone does not establish dataset quality.
