# Agent working agreement

Follow the controller's current work order. Keep branches, candidates, commits and raw evidence local. Do not push or open a pull request without authorization.

Write instructions, hypotheses, plans, reflections, lane notes and progress summaries in English. Keep Chinese dialogue examples and bot replies in Chinese, clearly separated as quoted task data. Translate a whole instruction block rather than mixing prose languages within it. See the [language policy](docs/language-policy.md).

## Scope and ownership

- The [shared prompt](prompts/system.md) defines the common task. The [role configuration](penguin/projects.json) defines roles and file permissions. Edit only your assigned `bot/<module>.py` and `bot/lanes/<role>/` files. Include new helpers in the commit.
- The conversation-state lane owns shared memory. Other lanes read it. Plugins can implement `answer(history, memory)`. Return a nonempty string (score `1.0`), `(score, reply)`, `{"score": score, "reply": reply}`, or `None` to leave the request to another module.
- Build from an empty directory using the standard library and `Bot.reply(history) -> str`. Answer offline on a CPU. Register any local knowledge source, license and version before use. Do not import an old bot, knowledge base, answer sheet or block of answer rules as the starting implementation.
- Optimization agents may use only their authorized workspace, public development questions and public feedback. Public quality reviewers have the same question access. Independent evaluators own hidden materials and logs. Keep keys and hidden data out of the worktree and Git.
- Do not answer by matching IDs, complete test strings, fixed answer lists, test paths or item order. Rules must work across changed facts, wording and scenarios. Explain how changed-input examples test the intended behavior.

## One task, one atomic candidate

1. Start from the assigned parent. Within at most eight requests: read relevant files together; implement a small rule and run `.local/self_check.py`; commit as soon as it passes. Read `AGENTS.md`, `bot/bot.py`, your module and supplied lane notes first. Check changed input values too. If the check fails, make at most one or two repairs within the remaining budget. Do not exhaust the budget without a commit.
2. Inspect the diff and staged files. Commit only files needed for the hypothesis. Hand over the parent, candidate commit, public examples and actual self-check evidence.
3. The controller retests the whole bot. Quality review is separate from authoring. Rejected candidates keep their evidence and rejection reason. A gain on one question does not excuse damage to previously correct answers.
4. Tasks in a batch share a parent. The controller applies each to the retained version and retests it. Only passing candidates are integrated. Keep new questions and scoring changes for a later frozen experiment.
5. Candidate commits describe author self-checks. The controller records acceptance or rejection in a separate public run branch. The next task starts from retained source, not the reporting branch. See the [run SOP](docs/run-and-archive-sop.md).

## English commit messages

Use English for the title and all five sections, in this order. State what was actually measured. For design or environment work, report document or preflight checks; do not present them as chatbot scores. Write “not tested” where applicable.

```text
<type>: <specific change>

Problem: What behavior did not meet the requirement?
Finding: Which public example, test or log showed the problem?
Change: What changed, why, and in which files or behavior?
Result: What improved, what stayed unchanged, and what still fails?
Evidence and metrics: Parent version, public case IDs, commands, passed/total counts and regression results.
```

One commit should explain one reviewable change. Do not claim controller acceptance or independent test gains before those checks run. Chinese dialogue examples and exact technical identifiers may remain in their original form.
