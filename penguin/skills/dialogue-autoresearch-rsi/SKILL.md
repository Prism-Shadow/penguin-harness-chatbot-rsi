---
name: dialogue-autoresearch-rsi
description: Autoresearch & RSI loop for growing a natural Chinese dialogue bot — 4-way human dialogue taxonomy, confidence-tiered routing, modular lane sub-plugins, and zero-regression atomic commits within an 8-request cap.
---

# Dialogue Autoresearch & RSI Skill

Use this skill in every development round to evolve `bot/` through small, generalizable, zero-regression commits.

## 1. Native Context & Durable State
- **User Memory (`MEMORY.md` / `rsi-state.md`)**: Automatically injected by PenguinHarness in `# Memory -> ## User memory`. Check it first for this lane's current sub-skill scores, active sub-plugins, and regression guardrails from earlier rounds of the current run.
- **Persistent Plan (`.local/PLAN.md`) & Experiment Ledger (`.local/results.tsv`)**: Track 3-pillar (`everyday`, `knowledge_task`, `multi_turn`) progress and Keep/Discard history across rounds.
- **Lane Blackboard (`.local/lane-notes/<role>.md`) & Saved Drafts (`.local/drafts/`)**: If the previous round left an uncommitted draft, copy or refine `.local/drafts/<file>.py` and run `python3 -B .local/self_check.py && git add ... && git commit` immediately.

## 2. 4-Way Human Dialogue Taxonomy & Confidence Tiers
1. **Greeting & Persona (`answer_routing`, score `0.5`)**: Warm, natural 1-2 sentence greeting or offline assistant self-introduction.
2. **Sharing & Empathy (`answer_routing`, score `0.45~0.55`)**: Respond to the specific scenario (commute seat, 3-pointer, rain delay, cooking, quilt blown by wind, tiredness, farewell) with genuine human words not copied from the user's prompt. Never use robotic templates (`已收到您的…`, `确实得当心…别硬来`, `1. … 2. …`).
3. **Stating Facts / Constraints (`answer_routing`, score `0.2` on multi-turn non-question turns)**: Acknowledge user facts/corrections (`好嘞，记清楚了，不会弄混的`) without premature clarifying questions.
4. **Asking / Requesting (`1.0` specialist lanes; `0.8` 3-turn notice completion; `0.6` missing-slot clarification)**:
   - Single-turn modules (`len(history) == 1`) must guard `if len(history) != 1: return None`.
   - Multi-turn modules (`len(history) >= 2`) must guard `if len(history) < 2: return None` and iterate only over user turns `history[0::2]` (`memory["user_turns"]`).

## 3. Cross-Plugin Guardrails (Preventing False Positive Interceptions)
- **`single_clarify` (`bot/lanes/followup/single_clarify.py`)**: Trigger (`1.0`) ONLY when `len(history) == 1` AND the user explicitly delegates an action (`帮我/替我/麻烦/请你/通知/转告/预约/去借/去还/去买/去印`) with a missing slot. Never trigger on multi-item expense statements (`花了X元`) or preference declarations (`我想选…不超过X元`).
- **`constraints` (`bot/lanes/followup/constraints.py`)**: Parse candidate options ONLY when the final question explicitly lists parallel named options (via `：`, `；`, `、`, or `A…B…`). Never split an ordinary comma-separated question into fake options, and return `None` when revision/accounting cues (`备选/改成/换成/撤回/一共/平均/多少元/几点/几号`) appear.
- **`revision` (`bot/lanes/dialogue_state/revision.py`) & `reference` (`bot/lanes/followup/reference.py`)**: Scan all user turns after the initial primary/backup listing (`users[listing_index + 1:]`, including the non-question clauses of `users[-1]`) and support switching to `"备选/另一个"` directly; `reference.py` must return `None` whenever revision/cancellation cues (`备选/改成/换成/取消/撤回/撞了/冲突/加班`) are present.
- **`combine` (`bot/lanes/dialogue_state/combine.py` & `bot/lanes/reasoning/combine.py`)**: When a later user turn corrects an earlier amount (`不对，XX其实是B元` or `刚才那件退了/换成B元的`), overwrite the old amount instead of adding both old and new amounts. Only mention `转给发起人` or per-person split when the dialogue explicitly contains split/AA cues (`平摊/均摊/分摊/AA/发起人`); for ordinary totals use natural phrasing (`合起来一共是X元。`).
- **`math` (`bot/lanes/reasoning/math.py`)**: Handle discount multipliers (`打X折/八折/半价`) by multiplying the original price before adding/subtracting offsets; never sum the raw price and the discount offset directly.
- **`answer_routing` (`bot/answer_routing.py`)**:
  - Never trigger notice/relay drafting on objective reading comprehension prompts (`通知写着/通知说/公告写明` or questions ending with `哪样/哪个/多少`).
  - Always strip the user's delegation prefix (`（替我/帮我）在XX群里发个（更正）通知，`, `（在XX群里）跟/给XX说一声，`) and convert third-person `让他/她那边` into second-person `您那边/你那边`; never wrap the raw prompt inside `您好，…，麻烦您啦` (rejected as echo/robotic).
  - Distinguish the 4 assistant meta-questions without consecutive repetition (`0.52`): ① `你是谁` (offline assistant identity), ② `你能做什么` (list concrete capabilities: 常识、算账平摊、去重排序、拟通知、闲聊), ③ `你为什么运行` (run locally offline to respond anytime and help with calculation/knowledge/organization), ④ `你要干什么` (standing by for your instructions).
  - Support prior-turn recall questions (`0.75`): when the user asks `我前面说了要你做什么` or `看看前面我说了什么`, extract and summarize prior user turns `history[0::2][:-1]` (use distinct phrasings for the two questions to avoid consecutive repetition).
  - Handle vague shopping/task requests (`0.58`, e.g. `帮我购物`): ask what items/quantities/budget they want to buy and offer to organize a shopping list or calculate totals (never reply `好嘞，我这边记下了`).
  - Cover daily greetings (`早上好/晚安/在吗/谢谢`), daily open questions (`中午吃什么热乎推荐/睡不着怎么入睡/心情烦躁怎么平复/为什么周末过得快`), and non-refusal gentle fallback (`0.15`): instead of returning `None` at the end (which causes `暂时无法作答。`), return a `0.15` declarative, number-free gentle response (with anti-repeat rotation against `history[-2]`) so 1.0-score specialist lanes always win when matched while `abstain` drops to 0.
  - When a non-question user statement records expenses, plans, or candidate lists (`记一下/备忘/花了X元/备选有/要办X件事`), acknowledge it concisely (`0.35`, e.g. `好嘞，这几笔我都记下了，有变动随时说。`) before checking chitchat keywords (`打车/公交/地铁/加班`).
