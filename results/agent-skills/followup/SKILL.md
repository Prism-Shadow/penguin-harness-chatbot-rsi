---
name: dialogue-autoresearch-rsi
description: Self-evolving Autoresearch & RSI meta-skill for building an offline Chinese dialogue bot — 3-step atomic execution loop, 4-way dialogue intent taxonomy, 5-tier confidence routing, and objective diagnostic-driven refinement.
---

# Dialogue Autoresearch & RSI Meta-Skill

Use this meta-skill in every development round to evolve `bot/` through generalizable, de-lexicalized, zero-regression commits within the hard request cap.

## 1. Native RSI Context & 3-Step Execution Loop
- **Native Context & Evolving Artifacts**:
  - **User Memory (`MEMORY.md` / `rsi-state.md`)**: Automatically injected by PenguinHarness under `# Memory -> ## User memory`. Inspect it first for this lane's current sub-skill pass rates, failure mode breakdown, and recent round decisions.
  - **Self-Evolving Skill (`SKILL.md` / `.local/SKILL.md`)**: Initialized as a clean meta-skill seed at B0 and automatically updated after each round with verified in-run patterns and regression guardrails in Section 4.
  - **Persistent Plan (`.local/PLAN.md`) & Experiment Ledger (`.local/results.tsv`)**: Track 3-pillar (`everyday`, `knowledge_task`, `multi_turn`) progress, health metrics, and Keep/Discard history across rounds.
  - **Lane Blackboard (`.local/lane-notes/<role>.md`) & Saved Drafts (`.local/drafts/`)**: Record prior attempts, regressions, cross-lane interceptions, and any uncommitted draft files for immediate recovery.
- **3-Step Execution Loop (Hard Cap: 8 Model Requests)**:
  1. **Step 1 — Batched Read & Localization**: In your first tool call, read `AGENTS.md`, `bot/bot.py`, your lane module (and `bot/memory.py` when shared memory is active), plus `.local/lane-notes/<role>.md` or `.local/drafts/` if present. Combine these with the work order's objective target diagnostics to localize the failure mode.
  2. **Step 2 — De-Lexicalized Rule Abstraction**: Implement minimal, generalizable syntax and slot operators in your lane entrypoint or modular sub-plugins under `bot/lanes/<role>/*.py`. Extract entities, numbers, and conditions dynamically from user turns rather than hardcoding prompt-specific nouns or literal reference answers.
  3. **Step 3 — Atomic Self-Check & Commit**: In a single shell command, chain verification and Git delivery:
     `python3 -B .local/self_check.py && git add -- <modified_paths> && git commit -m "..."`
     Never split `self_check.py` and `git commit` across separate model turns. If `self_check.py` fails (non-zero exit), refine within your remaining request budget and re-run the chained command.

## 2. Dialogue Intent Taxonomy & Confidence-Tiered Architecture
- **4-Way Dialogue Intent Taxonomy**:
  1. **Social Greeting & Assistant Meta-Inquiry**: Natural, concise conversational responses (aim for 5–20 Chinese characters for casual/social/life turns, strictly at most 45 characters; full notice drafting and multi-condition clarifications may use the length required to cover all elements) for greetings, assistant identity/capability/purpose/status inquiries, and open-ended casual topics. Disambiguate user-subject queries (e.g., asking about the user's own schedule) from assistant-subject queries.
  2. **Experience Sharing & Empathy**: Respond to daily life scenarios with context-appropriate sentiment polarity and natural wording. Maintain sentiment consistency (never reply with celebratory phrases to complaints or negative experiences) and avoid repetitive templates.
  3. **Fact / Constraint Statement & Mid-Turn Correction**: When the user states facts, records items/numbers, or clarifies a distinction without asking a question, acknowledge and register the statement concisely without premature questioning.
  4. **Task Request & Factual Reasoning**: Deterministic formatting, knowledge retrieval, quantitative reasoning, multi-turn state tracking, missing-slot clarification, and message drafting.
- **5-Tier Confidence Routing Protocol (`(score, reply)`)**:
  - **Tier 1 (`1.0`) — Specialist Deterministic Rules**: Used by `formatting`, `reasoning`, `dialogue_state`, `followup`, and `knowledge` when structural and semantic preconditions strictly match. Never use fractional scores (such as `0.96` or `0.99`) to override sibling modules.
  - **Tier 2 (`0.72 ~ 0.85`) — Multi-Turn Context Continuation & Recall**: Used for 3-turn drafting completion after slot supplementation, short attribute/specification follow-ups to a prior assistant question, and summarizing or recalling prior user turns (`history[0::2][:-1]`).
  - **Tier 3 (`0.45 ~ 0.65`) — Single-Turn Drafting, Disambiguation & Concise Daily Response**: Used by `answer_routing` for complete single-turn message drafting (stripping delegation prefixes and converting pronouns), underspecified generic request inquiry, offline capability boundary explanation, subject disambiguation, and empathetic daily conversation.
  - **Tier 4 (`0.30 ~ 0.40`) — Non-Question Statement Registration**: Used when a user turn contains no question mark or interrogative cue and states records, plans, or itemized notes.
  - **Tier 5 (`0.15 ~ 0.20`) — Mid-Turn Correction Acknowledgment & Non-Refusal Gentle Fallback**: `0.20` for explicit mid-turn correction reminders; `0.15` at the end of `answer_routing` as a gentle, non-interrogative, number-free safety net that prevents abstention and avoids consecutive repetition.
- **Turn-Length & Speaker Indexing Contracts**:
  - **Single-Turn Guard**: Single-turn specialist rules must guard `if len(history) != 1: return None`.
  - **Multi-Turn Guard**: Multi-turn specialist rules must guard `if len(history) < 2: return None` and verify that the final turn `history[-1]` is an actual question or request before triggering answer synthesis.
  - **Even-Indexed User Turn Contract**: `history` strictly alternates `[user_0, assistant_1, user_2, assistant_3, ..., current_user]`. Always iterate exclusively over `history[0::2]` (or `memory.get("user_turns")`) when extracting user facts, numbers, options, or revisions so assistant replies are never double-counted.

## 3. Diagnostic-Driven Refinement Protocol
Use the objective feedback emitted by `.local/self_check.py` and the work order's diagnostic summary to guide targeted fixes:
- **`reason` (Primary Failure Mode)**:
  - `fallback_or_echo`: The bot abstained, returned a static fallback, or echoed the user prompt. Add coverage for the intent pattern or strip delegation prefixes when drafting.
  - `should_answer_directly`: The reply contained a question mark when `label.action == "answer"`. Remove unnecessary counter-questions on direct answer cases.
  - `expected_targeted_question`: `label.action` requires clarification (`ask`), but the reply made a declarative statement without asking a question.
  - `guesses_before_clarifying` / `conflicting_claim`: The reply included a forbidden or ungrounded token from `label.incompatible`.
  - `required_detail_missing`: The reply omitted one or more required semantic groups from `label.must`.
  - `wrong_format_or_value`: Output failed `exact` string normalization against the target format specification.
  - `robotic_or_verbose`: Reply matched a prohibited robotic phrase or exceeded length caps for casual/clarification skills.
- **`missing_must` & `hit_incompatible`**:
  - Inspect `missing_must` to see which semantic concept groups were omitted from your reply.
  - Inspect `hit_incompatible` to see which exact tokens in your reply conflicted with the dataset's negative constraints (such as ungrounded assumptions, unrequested domain phrases, or superseded values).
- **`intercepted` & `regressed`**:
  - If a guard case appears in `intercepted` or `regressed`, your rule's precondition is too broad and captured a case belonging to another skill or turn structure. Tighten the entry guard (check `len(history)`, question cues, or explicit domain markers) and return `None` when uncertain.
- **`human_diagnostics`**:
  - Resolve `unexpected_question_on_statement` by ensuring non-question statements do not receive interrogative replies unless `label.action` requires clarification.
  - Resolve `consecutive_repeat_detected` by varying phrasing when `norm(reply) == norm(prev_reply)`.

## 4. In-Run Evolved Patterns & Guardrails (Auto-Evolved)
- **Active Lane Snapshot (`followup` / Clarification and follow-ups)**: target=`bot/followup.py` | sub-skills=`single/clarify=5/15, pair/clarify=10/20, pair/reference=6/20, pair/revision=10/20, pair/constraints=8/20` | unsolved_failure_modes=`fact_error=1, detail_missing=48, action_mismatch=11`
- **Verified Accepted Rule Abstractions (`decision == "accepted"`)**:
  - **Round 10 (`followup`, accepted)** (targets: `development-pair-reference-002-a, development-pair-reference-002-b, development-pair-reference-005-a, development-pair-reference-005-b`): followup: add multi-turn option reference resolution plugin | Change: Add bot/lanes/followup/reference.py guarded by len(history)>=2 and final-turn questions to resolve user-selected parallel options via character bigram overlap.
  - **Round 15 (`followup`, accepted)** (targets: `development-single-clarify-003, development-single-clarify-007, development-single-clarify-011, development-single-clarify-015`): followup: add single-turn missing-parameter clarification plugin | Change: Add bot/lanes/followup/single_clarify.py guarded by len(history)==1 to ask targeted clarification questions for incomplete delegated tasks while ignoring gratitude statements and generic pronouns.
  - **Round 19 (`followup`, accepted)** (targets: `development-pair-constraints-008-a, development-pair-constraints-008-b, development-pair-constraints-002-a, development-pair-constraints-002-b`): followup: add multi-turn numerical and attribute constraint solver | Change: Add bot/lanes/followup/constraints.py guarded by len(history)>=2 to accumulate user-turn constraints and match candidate options.
  - **Round 25 (`followup`, accepted)** (targets: `development-pair-revision-002-a, development-pair-revision-002-b, development-pair-revision-005-a, development-pair-revision-005-b`): followup: add multi-turn primary/backup plan revision and withdrawal plugin | Change: Add bot/lanes/followup/answer.py guarded by len(history)>=2 to track primary vs. backup choices and late-turn withdrawals across user clauses.
  - **Round 29 (`followup`, accepted)** (targets: `development-single-clarify-002, development-single-clarify-008, development-single-clarify-013, development-single-clarify-004`): followup: add single-turn syntactic slot clarification plugin | Change: Add bot/lanes/followup/single_clarify_slots.py guarded by len(history)==1 to identify missing delivery times, purchase specs, and booking slots.
  - **Round 35 (`followup`, accepted)** (targets: `development-pair-clarify-002-a, development-pair-clarify-002-b, development-pair-clarify-005-a, development-pair-clarify-005-b`): followup: consolidate self-checked multi-turn routing band candidate | Change: Update bot/lanes/followup/route_bands.py and consolidate into one candidate commit on the assigned parent.
  - **Round 31 (`formatting`, cross-lane accepted)**: formatting: consolidate self-checked structured record transformation candidate | Change: Update bot/lanes/formatting/records.py and consolidate into one candidate commit on the assigned parent.
  - **Round 32 (`answer_routing`, cross-lane accepted)**: answer_routing: consolidate self-checked single-turn writing and greeting candidate | Change: Update bot/answer_routing.py and consolidate into one candidate commit on the assigned parent.
  - **Round 34 (`dialogue_state`, cross-lane accepted)**: dialogue_state: consolidate self-checked multi-turn revision tracking candidate | Change: Update bot/lanes/dialogue_state/revision.py and consolidate into one candidate commit on the assigned parent.
- **Regression & Cross-Lane Interception Guardrails (`regression` / `no_improvement` / `intercepted`)**:
  - **Round 6 (`knowledge`, `regression`)**: regressed on `development-single-life-010`
  - **Round 6 Cross-Lane Interception (`knowledge`)**: `development-single-life-010` from `answer_routing` intercepted by `knowledge` (reason=`required_detail_missing`)
