# Experiment design

## 1. Research question

Given a task description, public development conversations and a fixed request budget, can PenguinHarness and DeepSeek build an offline Chinese chatbot from scratch? After the first working version, does further iteration improve answers to new questions?

The output is a standard-library Python program, not a trained language model. Its interface is `Bot.reply(history) -> str`. History alternates user and assistant messages and ends with the current user message. Each evaluation supplies the full history for that case. This interface does not impose a two-turn limit.

**B0** is the fixed fallback scaffold. **B1** is the first valid candidate that improves public performance within two tasks and at most 16 model requests; freeze its commit immediately. If no B1 is delivered, record that failure and stop. **Final** is selected by independent validation after optimization. Test these milestones together, and also report `dev_final`, the public-development choice.

## 2. Responsibilities and order

| Responsibility | Work | Access |
| --- | --- | --- |
| Conversation-state developer | Own shared facts, references, confirmations, withdrawals and constraints | Public data, feedback and assigned source |
| Answer developers | Read state; answer, clarify, calculate, format or draft | Public scope; no ownership of shared state |
| Public quality reviewer | Check public labels, replay conversations and review evidence | Public materials; do not review one's own candidate |
| Controller and watchdog | Dispatch, reserve requests, check candidates, retest, retain or reject, stop safely | Development records and handoff state |
| Independent evaluator | Freeze hidden sets, select a version, test and arrange blind judging | Hidden materials and frozen candidates under a separate account |

Prepare questions and scoring while checking engineering with fake data. Both must pass before coding starts. Then build B0/B1, iterate on public failures, stop optimization, select with validation and finally test.

Current defaults are six coding lanes, up to four concurrent tasks, four scheduler passes and 256 total requests. Each task reserves at most eight requests. B1 work is serial. State work is separated where dependencies require it. Whole-bot integration is always sequential. Earlier serial/112-request runs are historical evidence, not current defaults. See [roles and concurrency](roles-and-concurrency.md).

The observer's one-hour checkpoint is not a controller deadline. Request exhaustion, pass limits or a pass without qualifying score progress can end a run earlier. A task with no events for 300 seconds, or lasting 900 seconds, is interrupted. Before continuing, confirm an idle session and reconcile requests. Unknown state or incomplete accounting blocks handoff. Record preparation and blind-judge costs separately.

## 3. Data splits and question design

| Split | Main conversations | Purpose |
| --- | ---: | --- |
| Development | 240: 120 single-turn and 60 pairs | Questions, labels and detailed failures visible to agents |
| Validation | 96: 48 single-turn and 24 pairs | Compare B1 and at most three frozen candidates after optimization |
| Test | 96: 48 single-turn and 24 pairs | Compare locked versions once after final selection |

Each pair contains two conversations. Development is 2.5 times either hidden set. Half of each set is multi-turn. Each adds 12 robustness checks, reported separately. A turn means one user message, including the final question. Three quarters of multi-turn examples have two to four user turns; the remainder have five to seven.

Single-turn questions cover social replies, advice, knowledge, supplied material, arithmetic, formatting, drafting and clarification. Multi-turn pairs cover references, corrections, constraints, answering versus asking, combined facts/calculations and revisions. See [data and metrics](benchmark-and-metrics.md).

### Construction and labeling

1. **Split by scenario family before writing variations.** Keep originals, counterfactuals, paraphrases and distractions together. Use new contexts across sets. Current hidden sets match development skill structures; this tests transfer within those structures.
2. **Test dependence on meaning.** Change a key fact and require a changed answer. Change only wording and require a stable answer. Add an unrelated place, amount or plan without changing the target answer. Include unconfirmed suggestions and missing information.
3. **Label action and content.** Specify whether to answer, ask or write; required points; accepted alternatives; conflicts; and formats. Calibrate with correct paraphrases, wrong answers, the opposite pair's answer and generic replies.
4. **Freeze and isolate.** Record SHA-256 fingerprints. Keep public data in Git and hidden data under the evaluator account. Candidate runtime receives text, not labels. Test actual access permissions.

Before launch, check simple counter-strategies: read only the final question, choose the latest value, always ask, or list all options. Purpose-built checks should reject them. This reduces shortcuts; it does not prove that all memorization or leakage has been ruled out.

## 4. Development acceptance

Check the parent, paths, commit format, source fingerprint and offline execution. Retest against the current retained bot, including public robustness probes and live checkpoints. Reject any loss on previously correct protected items, even if total scores rise.

Normally strict pairs, objective single-turn questions or open-content checks must improve, with no component declining. Live-checkpoint improvement can also qualify. A state-only update has a narrow exception: active shared-memory changes with no regression may be accepted at the same score, without repeating score-neutral acceptance at the same rank. See [workflow.py](../controller/workflow.py).

Fixed-history evaluation gives each version the same conversation. Live checkpoints preserve each bot's own replies as conversation continues. The first isolates a decision; the second reveals how an early error affects later answers. Public live checks are not independent hidden tests.

## 5. Selection and interpretation

After all optimization sessions stop, freeze at most three distinct accepted sources by public ranking. No validation questions, scores or admission decisions return to optimization.

A candidate must preserve B1's correct scored items and robustness checks, and must not reduce objective single-turn performance. It must gain at least two strict pairs, **or** gain strict pairs and improve at least two scenario families. Eligible versions are ranked by pairs, improved families, multi-turn items, objective single-turn items and keypoints, then changed-file count and registered order. If none qualifies, retain B1. See [split policy](../benchmark/split-policy.json).

Lock final source before opening the test set. Report B0, B1, `dev_final` and Final with numerators and denominators, time, requests, invalid candidates and stopping reason. Content checks and blind judgments are separate; preparing judge packets does not complete judging.

Twenty-four test pairs can expose useful failures, but a gain of one or two pairs is weak evidence for broad capability. Repeated comparable runs are needed to estimate reliability. Once hidden failures guide debugging, retire that set from independent testing and freeze a new one for the next experiment.
