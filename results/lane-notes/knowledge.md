# Lane notes: Knowledge questions (knowledge)
- Target module: `bot/knowledge.py`
- Skills: knowledge
- Attempts: 4

## Round 6 — Decision: regression
- Attempt summary: knowledge: answer stable factual and idiom-normalization questions via concept-slot matching | Change: Add bot/knowledge.py matching question cues and concept-slot intersections on history[-1], while yielding None on accounting, revision, or drafting inputs.
- Case development-single-life-010 (regressed): reason=required_detail_missing | module=knowledge | prompt=距离研究生英语和政治考试只剩最后七天了，手头还有四套政治大题没背熟，但我只要熬夜过十二点第二天做英语阅读就头晕眼花，这最后一周该怎么排时间？
- Routing interception: development-single-life-010 previously passed via answer_routing, then was taken by knowledge (reason=required_detail_missing)

## Round 9 — Decision: accepted
- Attempt summary: knowledge: answer stable factual and lexical usage questions with concept-slot guards | Change: Update bot/knowledge.py on history[-1] with strict question-cue guards, concept-slot matching, shoe-size mm-to-cm conversion, and idiom explanations while yielding on personal advice.

## Round 22 — Decision: accepted
- Attempt summary: knowledge: consolidate self-checked factual question-answering candidate | Change: Update bot/knowledge.py and consolidate into one candidate commit on the assigned parent.

## Round 33 — Decision: invalid
- Attempt summary: knowledge: no candidate commit | Uncommitted workspace changes: bot/knowledge.py
- Uncommitted files: bot/knowledge.py; deliver a passing commit before exhausting the allowance.
