# Building an offline Chinese chatbot with coding agents

This project asks a simple question: **can AI coding agents build a useful chatbot, then improve it through repeated tests, without putting a language model inside the chatbot?**

PenguinHarness runs DeepSeek coding agents. They write Python code, test it on Chinese conversations and submit changes. A separate controller checks each change and keeps it only if it meets the experiment's rules. The finished chatbot runs on a CPU, uses the Python standard library and approved local knowledge, and answers without calling a large language model (LLM) or an online service.

The language model is the **programmer**, not the chatbot's answer engine. Here, *recursive self-improvement* (RSI) means repeated code changes guided by test results and notes from earlier attempts. It does not mean training model weights.

## What the experiment tries to show

The bot should answer everyday questions, use facts supplied in a conversation, do simple calculations, follow formatting requests and keep track of corrections and constraints. It should ask a useful question when information is missing.

For example, a user first chooses the east gate, confirms a change to the west gate, then says the east gate is only a backup. Asked where to meet, the bot should answer “the west gate.” A similar conversation with a different confirmed gate should lead to a different answer. This checks whether the program uses the history, rather than memorizing the final question.

We keep three milestones to distinguish building the first version from improving it:

| Version | Meaning | What the comparison tells us |
| --- | --- | --- |
| **B0** | Fixed starting program with a fallback reply and no answer rules | The starting point |
| **B1** | First valid agent-written version that improves the public development score | What the agents built from scratch |
| **Final** | Version selected after development stops, using an independent validation set | What later iteration added beyond B1 |

All three take the same final test. Reports also show `dev_final`, the public-development choice, so readers can see whether independent selection chose a different version.

This is a small experiment in automated software development. Passing its benchmark does not establish general conversation ability. A polite but empty reply is still a poor answer, even if it avoids saying “I cannot answer.”

## How one run works

1. **Prepare and freeze the materials.** Record the code, data and scoring versions. Check permissions, candidate handoff and stopping behavior with fake questions before using a model.
2. **Create B0 and freeze B1.** The controller installs the starting program. Agents have at most two tasks and 16 model requests to produce B1. Otherwise the run stops and records the failure.
3. **Repeat small development tasks.** An agent receives public failures, its file permissions and the current source version. It tests one change and makes an atomic Git commit: one reviewable change with evidence.
4. **Retest the whole bot.** The controller checks and scores the candidate. Accepted changes become the next starting version. Rejected changes remain in the record but do not replace the retained code.
5. **Select and test independently.** After optimization sessions stop, a separate evaluator compares at most three registered candidates on validation questions. It locks the final code before opening the test set.

After launch, the controller handles dispatch, evaluation and record keeping. Observing a run does not change its rules or send a new optimization task.

## Who does what

A *lane* is a coding role with its own permitted files. Six lanes share one bot:

| Lane | Responsibility |
| --- | --- |
| Conversation state | Maintain shared memory: facts, plans, corrections and constraints |
| Reply composition | Handle everyday conversation, message drafting and fallback replies |
| Follow-ups | Resolve references and ask for missing information |
| Knowledge | Answer stable factual questions |
| Reasoning | Read supplied material and calculate from it |
| Formatting | Produce requested formats and revise text |

The state lane owns shared memory. Other lanes read it. Agents work in separate checkouts. Tasks in the same batch start from the same code; the controller applies and retests their changes one at a time.

Six roles do not mean six agents must run at once. Current launch defaults are **up to four concurrent tasks, four scheduler passes and 256 model requests**. Each task has an eight-request limit. State work is scheduled separately where needed. These are settings to record and compare, not proof that four-way concurrency is best.

## Data and feedback

The benchmark contains synthetic Chinese conversations across everyday chat, advice, factual questions, reading, arithmetic, formatting, writing and clarification. Multi-turn tasks include references, corrections, retained constraints, combined information and revisions.

| Split | Single-turn questions | Multi-turn pairs | Total conversations | Visible during optimization? |
| --- | ---: | ---: | ---: | --- |
| Development | 120 | 60 | 240 | Yes: questions, labels and item-level feedback |
| Validation | 48 | 24 | 96 | No: neither questions nor scores |
| Test | 48 | 24 | 96 | No: opened only after final code is locked |

A pair contains two conversations. It passes only when **both answers are correct**. Each split also has 12 separate paraphrase and distraction checks. Public live-dialogue checkpoints test successive replies using the bot's own earlier answers.

Related versions of one scenario stay in the same split. Changing a key fact should change the answer; changing only wording or adding irrelevant information should not. Hidden sets use new scenarios but share task structures with development. That tests transfer within these task types, not unrestricted generalization.

Scores include correctly answered questions, complete multi-turn pairs and required answer points. Open-ended replies also have content checks, but those cannot establish naturalness or usefulness. Independent anonymous comparison against reference replies is a separate evaluation step. See [data and scoring](docs/benchmark-and-metrics.md).

## Try the workflow

Use Linux or WSL with Python 3.10+, Git, Bubblewrap and `runuser`. The agent service needs PenguinHarness and a working model provider. The bot itself needs no model key.

Start from the repository root with these **no-model checks**:

```bash
python3 -B controller/setup_repro_env.py
python3 -B controller/preflight_chain.py --out /tmp/rsi-preflight.json
python3 -B benchmark/verify_corpus.py
```

The fake-chain check exercises candidate delivery, acceptance, rejection, publication and evaluation gates. Its scores are simulated workflow evidence, not chatbot results.

For real model tasks, follow the [reproduction guide](docs/reproduction-guide.md). It explains the two system accounts, service setup, read-only launch check and explicit start command. Public development data and scoring code are included. **Sealed validation and test questions are not included in the public checkout.** Without them, use development-only mode; do not call its results an independent test.

Model requests are a spending limit, not a timer. A run can finish before an hour if it reaches its request limit, pass limit or no-progress condition. Individual stalled tasks also have watchdog limits. The [operations guide](docs/controller-operations.md) explains observation and recovery.

## Where to see progress

Within a run directory:

| Location | Contents |
| --- | --- |
| `public-git/` | Public Git history: accepted code plus round reports; reports only for rejected rounds |
| `round-*.json`, `answers-*.json` | Local decisions and detailed development answers |
| `dispatch.json` | Request use, active reservations and stopping state |
| `PLAN.md`, `results.tsv`, `lane-notes/` | Plans, results and notes carried between tasks |
| `handoff.json` | Frozen versions sent to independent evaluation |

```bash
git -C <run-directory>/public-git log --first-parent --oneline
python3 -B controller/main.py observe --run-dir <run-directory>
python3 -B controller/report_run.py --run-dir <run-directory>
```

The controller makes public round commits. Coding agents make candidate commits. Raw logs, credentials and hidden answers stay out of the public branch. Nothing is pushed automatically.

## Further reading

| Document | Purpose |
| --- | --- |
| [Experiment design](docs/experiment-design.md) | Research question, versions, split rules and selection |
| [Agent agreement](AGENTS.md) | File ownership, development loop and English commit format |
| [Shared task prompt](prompts/system.md) · [Role configuration](penguin/projects.json) | Instructions used by the experiment |
| [Roles and concurrency](docs/roles-and-concurrency.md) | Shared memory, scheduling and resource choices |
| [Run and archive SOP](docs/run-and-archive-sop.md) | What to record before, during and after a run |
| [PenguinHarness setup](docs/penguin-setup-and-handoff.md) | Projects, agent state and workspaces |

The design draws on [PyBot](https://github.com/huggingface/pybot) and its [swarm experiment report](https://huggingfaceswarms-scaling-swarms.hf.space/): shared instructions, clear roles, shared memory and whole-bot checks. This repository uses a smaller, controller-managed workflow and its own Chinese benchmark. Its scores are not directly comparable to PyBot's scores.
