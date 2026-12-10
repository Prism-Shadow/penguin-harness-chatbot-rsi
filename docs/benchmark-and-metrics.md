# Chinese dialogue benchmark: data and scoring

The benchmark tests whether a program can handle everyday Chinese requests, use conversation facts, follow corrections and ask for missing details. Examples are original synthetic dialogues written through separate Penguin Go Gemini Argon sessions, not private user logs.

The design draws on [PyBot](https://github.com/huggingface/pybot) and [SmolTalkBench](https://huggingface.co/datasets/HuggingFaceSwarms/SmolTalkBench), especially reference-answer comparison for open conversation. It adds explicit multi-turn pairs and rule-based diagnostics. These scores are not interchangeable with PyBot's preference scores.

## Size and conversation length

| Split | Single-turn | Multi-turn pairs | Main conversations | Extra robustness checks |
| --- | ---: | ---: | ---: | ---: |
| Development | 120 | 60 | 240 | 12 |
| Validation | 48 | 24 | 96 | 12 |
| Test | 48 | 24 | 96 | 12 |

A pair contains two conversations. The main sets contain 432 conversations and 108 pairs. Each split adds six paraphrase and six distraction checks. These share scenarios with their source questions, so they are reported separately.

One user message counts as one turn, including the final question. Development distribution:

| User turns | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Conversations | 120 | 28 | 34 | 28 | 20 | 6 | 4 |

See the [histogram](../benchmark/turn-count-histogram.png) and [manifest](../benchmark/corpus-manifest.json) for split statistics. Count user turns, not all entries in alternating history.

Single-turn skills are social conversation, advice, stable knowledge, reading material, arithmetic, formatting, drafting and clarification: 15 development examples and six per hidden set for each skill. Multi-turn skills are references, corrections, constraints, answering versus clarifying, combining facts/calculations and rewriting: ten development pairs and four per hidden set for each skill.

## How an example becomes a test

Public pair `development-pair-constraints-001` uses the same breakfast menu and final question in two conversations. One history requires an unsweetened option costing at most 10 yuan; the other requires an unsweetened option without pork filling. Correct choices differ. Both must pass.

This checks whether the bot retains a restriction and applies it to the menu. Always picking one item cannot pass both sides. Failure may still come from losing the constraint, reading the menu incorrectly or choosing the wrong response action. Inspect the answer and shared state to separate these causes.

Other examples include `development-single-knowledge-008`, distinguishing “川流不息” from “穿流不息,” and `development-single-material-001`, calculating a late fee from a library notice. Neither alone tests long-conversation memory.

## Metrics

| Metric | Meaning | Limit |
| --- | --- | --- |
| `total_passed` | Main questions passing active rule checks | Not a general conversation-quality score |
| `single.objective` | Correct factual, material, calculation, format and targeted clarification answers | Report skills and denominators |
| `multi.item` | Correct individual sides of multi-turn pairs | One correct side does not pass the pair |
| `strict_pair` | Pairs with both sides correct | Denominator is pairs, not conversations |
| `keypoints` | Required answer points found | Diagnostic; not a substitute for a correct answer |
| `single.content_proxy` | Required content in open-ended replies | Does not establish naturalness |
| Robustness | Paraphrase and distraction performance | Separate from main totals |
| Live checkpoints | Successive replies using the bot's own earlier answers | Public regression evidence |

Current scoring derives effective criteria for some rows originally marked `judge_only`. Raw manifest categories are therefore not necessarily the active scoring denominators. Use actual score output for the evaluated revision. Summaries group skills into `everyday`, `knowledge_task` and `multi_turn`; health diagnostics remain separate.

Reduced abstention means fewer replies matched the abstention detector. Generic acknowledgments may still fail to answer. No detected stock phrases also does not prove usefulness. Read actual answers alongside these counts.

## Scoring and blind comparison

Rule checks examine action, required points, conflicts and format. Short equivalent answers can pass. For an undecided user, a targeted question can pass; selecting an unsupported option should fail. Returning both conflicting options should not count as a correct direct answer.

An independent judge compares an anonymous bot answer and reference answer. A second session receives reversed positions. Report agreed wins, ties and losses, with disagreements and missing votes separately. The score is `(wins + 0.5 * ties) / agreed judgments`. Judge packets alone are not completed evaluation.

```bash
python -B -X utf8 benchmark/calibrate_metrics.py
python -B -X utf8 benchmark/verify_corpus.py
python -B -X utf8 benchmark/metrics.py inputs benchmark/development.json .local/dev-inputs.json
python -B -X utf8 benchmark/metrics.py score benchmark/development.json .local/dev-replies.json .local/dev-scores.json
```

Replies are a JSON string array in input order. Runtime receives dialogue arrays without IDs or labels. The external scorer reads labels.

Use `judge-packet <deck> <replies> <first-batch> <swapped-batch> <private-map>`, follow the unchanged [judge rubric](../benchmark/judge-rubric.md) in independent sessions, then use `judge-score <private-map> <summary> <first-votes> <swapped-votes>`. Keep packets, mapping and votes for verification.

## Quality checks and limits

The initial release recorded 31,104 cross-split literal comparisons with no identical normalized complete user inputs. It recorded blind review of 27 knowledge questions, 29 sampled multi-turn pairs and rechecks of nine revised groups. These are historical checks, not proof that every later revision received the same review.

Current hidden sets match development skill structures with different scenarios. Literal deduplication cannot prove semantic independence. A hidden set repeatedly used to guide framework changes is no longer an untouched final test.

Before each run, verify current hashes, references, valid alternatives and wrong-answer checks. Confirm the optimizer cannot read validation, test or either robustness file. Keep labels outside candidate runtime. Save actual failures to identify missed synonyms and weak labels for the next freeze.

[Development set](../benchmark/development.json) · [Robustness checks](../benchmark/development-robustness.json) · [Manifest](../benchmark/corpus-manifest.json)
