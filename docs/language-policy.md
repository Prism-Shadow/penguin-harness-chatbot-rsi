# Language policy

Use one language for each kind of content. Do not translate a few sentences inside an otherwise untranslated instruction.

| Content | Language |
| --- | --- |
| README, guides, filenames and code comments | English |
| Agent work orders, role instructions, plans, reflections and lane notes | English |
| Commit messages, controller status text, self-check guidance and report headings | English |
| Chinese benchmark questions, reference answers, answer labels and bot replies | Chinese, preserved verbatim |
| Original review receipts, historical logs and quoted evidence | Original language; clearly identified as evidence |
| Reading legacy fields or recognizing Chinese bot replies | Preserve the original matching strings |

For example, an English work order may have a `Public practice input:` heading followed by the original Chinese question on its own line. The question is evidence supplied to the task, not part of the English instruction. Do not translate it or alter its punctuation to make a language scan pass.

Likewise, `Bot.reply(history)`, file paths and metric names are technical identifiers. Keep them exact in either language.

`controller/language_checks.py` generates work orders, lane notes and a report with synthetic English payloads to catch untranslated framework text. It separately verifies that a Chinese question and reference answer survive unchanged. These checks are included in the fake-chain preflight. Only a small explicit list of legacy fields and Chinese reply detectors may remain as Chinese literals in the checked framework templates.
