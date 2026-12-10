# English documentation and commit format

This branch uses English for public documentation, filenames, candidate commit messages and controller-generated public round reports. Chinese dialogue examples, benchmark labels and original review receipts retain their original content.

## What changed

- The README introduces the experiment without assuming prior knowledge. Supporting guides describe the current defaults and mark older reviews and measurements as historical evidence.
- Document, review-receipt and histogram filenames use English. The histogram and receipt contents were not edited.
- New candidate commits require `Problem:`, `Finding:`, `Change:`, `Result:` and `Evidence and metrics:` in that order. English text is requested by the agent agreement and work orders. The controller generates English B0, salvage and public round commits.
- Reading a historical lane note still recognizes the old Chinese change field. That compatibility does not make the old schema valid for new candidate delivery.
- Shared and generated work orders, role descriptions, self-check guidance, plans, memory headings and report templates use English. Model IDs, role IDs, paths, task limits, dataset contents, scoring rules, budgets, scheduling logic, acceptance rules and bot runtime were not changed. Chinese dialogue payloads and legacy matching strings retain their original language. See the [language policy](language-policy.md).

## Local history

The original branch remains available as `experiment/from-scratch`. The new local `docs/english` history translates 43 commit messages; the already-English initial commit is unchanged. Each translated historical commit has the same file tree, authorship and timestamps as its original. Parent hashes change because Git hashes include commit messages and ancestry.

Historical review receipts and old commit references describe the original revisions. The local original-to-English map is stored at `.local/english-docs/history-map.json`. It is a local audit artifact and is not published automatically. Existing release tags and remote branches were not moved as part of this documentation change.

## Verification scope

Public corpus verification passed for 240 questions and 12 probes. Scoring calibration passed 21 rule fixtures, two pair fixtures and four blind-comparison fixtures. All benchmark bytes were compared with the original branch; the histogram was only renamed. Local document links and Python syntax were checked.

The follow-up language check generated 35 English outputs across bootstrap tasks, all six development roles, single/multi-turn work orders, self-check modes, lane notes and a report. A separate check preserved a Chinese question and reference answer unchanged. Legacy log-field and Chinese reply matching remain explicit exceptions. These checks exercise text generation without model requests or Linux sandbox execution.

A Windows Git exercise used fake scores to check English candidate acceptance, rejection of missing/empty/duplicate sections and the old schema, legacy log reading, accepted-source publication and report-only rejection. It also checked source-tree equality and that a private canary and raw candidate object were absent from the public repository. This exercise did not execute the Linux sandbox or call a model.

The full Linux fake-chain preflight could not run during this edit because WSL startup returned `Wsl/Service/WSAETIMEDOUT`, including for a simple `/bin/true` command. Run the documented full preflight after WSL is available and before a new experiment. The controller fingerprint has changed, so an older receipt must not be reused. No formal experiment was started for this change.
