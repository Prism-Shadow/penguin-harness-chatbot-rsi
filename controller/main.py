"""Command-line loop for from-scratch development and sealed evaluation."""
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from penguin_tasks import DEFAULT_TASK_HARD_SECONDS, DEFAULT_TASK_STALL_SECONDS, Dispatch
from public_history import PublicHistory
from roster import DEFAULT_PARALLEL, DEFAULT_REQUESTS, FAST_LANES, HEAVY_LANES, LANES, MAX_TASK_REQUESTS, PROMPT
from starter_bot import ORDER
from workflow import (ROOT, CAPABILITY_PATHS, PREFIXES, Development, Rejected, clone_local, development_rank, digest,
                      evaluate_bundle, export, frozen_handoff, git, git_bytes, independent_evaluation, inspect,
                      interceptions, lock, public_label, rank, read, regression, save)
from rule_score import norm, positive_hit


MAX_BOOTSTRAP_TASKS = 2
MAX_BOOTSTRAP_REQUESTS = 16
MAX_LANE_PASSES = 4
BOOTSTRAP_ROLE = "formatting"
BOOTSTRAP_FOCUS = (
    ("development-single-format-002", "Remove duplicate list entries in order and use the requested separator"),
    ("development-single-format-012", "Remove the specified suffix from each list entry, then join as requested"),
)


def setup_baseline(source, control):
    clone_local(source, control)
    if (control / "bot").exists():
        raise ValueError("from-scratch source must not contain a bot yet")
    (control / "bot").mkdir()
    (control / "bot/bot.py").write_bytes((ROOT/"controller/starter_bot.py").read_bytes())
    message = ("baseline: register the fixed fallback bot\n\n"
               "Problem: A zero-capability baseline is needed.\nFinding: The source contains no bot.\n"
               "Change: Install the fixed fallback scaffold.\nResult: End-to-end scoring is possible.\n"
               "Evidence and metrics: B0 for the from-scratch experiment; no model requests.\n")
    git(control, "add", "--", "bot/bot.py")
    git(control, "commit", "-m", message)
    return export(control, git(control,"rev-parse","HEAD"))


def bootstrap_order(parent, attempt, rows, self_check=True):
    example_id, focus=BOOTSTRAP_FOCUS[attempt-1]
    row=next((row for row in rows if row["id"]==example_id),None)
    pub_lbl=public_label(row) if row is not None else None
    example="" if row is None else (
        f'Public practice input:\n{row["prompt"]}\nPublic reference answer:\n{pub_lbl["reference"]}\n'
        f'Public scoring labels:\n{json.dumps(pub_lbl,ensure_ascii=False)}\n'
    )
    check_cmd=("python3 -B .local/self_check.py to verify public targets and guards, then test Bot().reply([user_input]) with changed input values"
               if self_check else "python3 -B to test Bot().reply([user_input]) with changed input values")
    chain_hint=(" (example: python3 -B .local/self_check.py && git add -- bot/formatting.py && git commit -m ...; chain the check and commit with && in one shell command)"
                if self_check else " (chain the check and commit with && in one shell command)")
    no_probe=("The guard for this task requires returning None for unrelated formatting requests, preserving the fallback. Do not read or parse .local/ files: the complete example and labels are already supplied, and browsing internals can exhaust the eight-request allowance before delivery.\n"
              if self_check else "")
    return (f"Bootstrap task. Hard limit: this session has {MAX_TASK_REQUESTS} model requests; exceeding request {MAX_TASK_REQUESTS} triggers interruption. "
            "Read AGENTS.md and bot/bot.py together in the first tool call, then implement the change. "
            "The bootstrap workspace checks out only these required paths. The controller verified the parent. Detached HEAD is expected; commit on it directly.\n"
            f"Parent Git commit: {parent}. Edit only bot/formatting.py. Capability: {focus}.\n"
            "Implement answer(history, memory): return a string for supported requests and None otherwise. Bot().reply(history) calls the module automatically. "
            "Start with a minimal reusable rule. Scope and public examples are supplied; do not read the whole question bank, scorer or architecture documentation.\n"
            f"{no_probe}"
            f"{example}"
            "Extract content and format requirements from actual input. Preserve the fallback elsewhere. Do not hardcode example IDs, full questions, names or reference answers.\n"
            f"Use one exec_command call to write the code, run {check_cmd}, "
            f"and, after the check passes, run git add -- bot/formatting.py and git commit{chain_hint}. Do not defer the commit to the next model request. "
            "If checks fail, repair within the remaining allowance before committing. "
            "Write one candidate Git commit in English, with these five section prefixes in order: "
            "Problem:, Finding:, Change:, Result:, Evidence and metrics:. State actual measurements. "
            "The controller handles whole-bot development scoring. Return the candidate hash and end this task.")


def _summarize_target_diagnostics(current, live_targets=()):
    items=[]
    single_count=0
    multi_count=0
    action_counts={}
    reason_counts={}
    for item in current or ():
        if not isinstance(item,dict):
            continue
        hist=item.get("history") or ()
        runtime_len=len(hist)+1
        if runtime_len==1:
            single_count+=1
            turn_tag="len(history)==1(single-turn)"
        else:
            multi_count+=1
            turn_tag=f"len(history)=={runtime_len}>=2(multi-turn)"
        label=item.get("label") or {}
        action=label.get("action") or "answer"
        action_counts[action]=action_counts.get(action,0)+1
        reason=item.get("reason") or "unsolved"
        reason_counts[reason]=reason_counts.get(reason,0)+1
        module=item.get("module") or "unknown"
        reply=str(item.get("reply") or "")
        reply_norm=norm(reply)
        hit_incomp=[
            tok for tok in label.get("incompatible",())
            if isinstance(tok,str) and tok and (tok in reply or positive_hit(reply_norm,tok))
        ]
        missing_must=[
            grp for grp in label.get("must",())
            if isinstance(grp,(list,tuple))
            and not any(isinstance(tok,str) and tok and (tok in reply or positive_hit(reply_norm,tok)) for tok in grp)
        ]
        detail=f"{item.get('id','?')} [{turn_tag}, module={module}, action={action}, reason={reason}"
        if hit_incomp:
            detail+=f", hit_incompatible={hit_incomp}"
        if missing_must:
            detail+=f", missing_must={missing_must[:2]}"
        detail+="]"
        items.append(detail)
    for lt in live_targets or ():
        if not isinstance(lt,dict):
            continue
        for chk in lt.get("checks",()):
            if not isinstance(chk,dict) or chk.get("pass") is True:
                continue
            turn=int(chk.get("turn",1))
            runtime_len=2*turn-1
            if runtime_len==1:
                single_count+=1
                turn_tag="len(history)==1(single-turn)"
            else:
                multi_count+=1
                turn_tag=f"len(history)=={runtime_len}>=2(multi-turn)"
            label=chk.get("label") or {}
            action=label.get("action") or "answer"
            action_counts[action]=action_counts.get(action,0)+1
            reason=chk.get("reason") or "unsolved"
            reason_counts[reason]=reason_counts.get(reason,0)+1
            module=chk.get("module") or "live"
            reply=str(chk.get("reply") or "")
            reply_norm=norm(reply)
            hit_incomp=[
                tok for tok in label.get("incompatible",())
                if isinstance(tok,str) and tok and (tok in reply or positive_hit(reply_norm,tok))
            ]
            missing_must=[
                grp for grp in label.get("must",())
                if isinstance(grp,(list,tuple))
                and not any(isinstance(tok,str) and tok and (tok in reply or positive_hit(reply_norm,tok)) for tok in grp)
            ]
            cid=f"{lt.get('id','?')}:{turn}"
            detail=f"{cid} [{turn_tag}, module={module}, action={action}, reason={reason}"
            if hit_incomp:
                detail+=f", hit_incompatible={hit_incomp}"
            if missing_must:
                detail+=f", missing_must={missing_must[:2]}"
            detail+="]"
            items.append(detail)
    if not items:
        return ""
    act_str=", ".join(f"{k}={v}" for k,v in action_counts.items())
    rsn_str=", ".join(f"{k}={v}" for k,v in reason_counts.items())
    return (
        f"Turn structure (single-turn len(history)==1: {single_count}, multi-turn len(history)>=2: {multi_count}) | "
        f"Expected actions (label.action: {act_str}) | Failure reasons (reason: {rsn_str}) | "
        f"Item diagnostics: {'; '.join(items)}"
    )


def work_order(parent, role, previous, current, guards=(), role_note=None, self_check=True, *,
               has_memory=False, live_targets=()):
    lane=LANES[role]
    feedback=[{key:row[key] for key in ("role","decision","rank","regressed","intercepted") if key in row}
              for row in previous]
    notes=[role_note] if isinstance(role_note,dict) else list(role_note or ())
    latest_note=notes[-1] if notes else None
    board_hint=f", and .local/lane-notes/{role}.md if present" if self_check else ""
    subdir=f"bot/lanes/{role}/"
    draft_rel=None
    if self_check and latest_note and latest_note.get("uncommitted_draft"):
        draft_name=Path(latest_note.get("uncommitted_draft_file") or lane["path"]).name
        draft_rel=f".local/drafts/{draft_name}"
    draft_hint=(f"; the previous full uncommitted draft is saved at {draft_rel}. Read it or copy it back to {lane['path']} and continue the repair rather than starting over"
                if draft_rel else "")
    use_mem=bool(has_memory and role!="dialogue_state")
    mem_read=", bot/memory.py" if use_mem else ""
    mem_except=" (except shared memory in bot/memory.py)" if use_mem else ""
    focus_skill=next((item.get("skill") for item in current if isinstance(item,dict) and item.get("skill")),None)
    is_single_batch=bool(current) and all(not item.get("history") for item in current if isinstance(item,dict))
    is_multi_batch=bool(current) and any(item.get("history") for item in current if isinstance(item,dict))
    if role=="answer_routing":
        role_guard=(
            "This is the final reply-composition/fallback lane. For casual conversation, greetings, empathy and everyday advice, aim for 5-20 Chinese characters, at most 45; avoid lectures and stock phrases. Drafts and multi-condition clarification must include all required information. Return (score, reply) using five tiers. Bot.reply chooses the global maximum and specialists use 1.0. At the final fallback, return a gentle statement with score 0.15 rather than None: "
            "1. Continuation and recall (0.72-0.85): when len(history) == 3 and the user supplies details after the assistant requested them for a draft, remove the original delegation prefix and produce the complete message with a suitable greeting; do not repeat that request when len(history) > 1. If a user supplies only an attribute after being asked for the object, acknowledge the attribute at 0.76 and still ask for the specific object. For recall requests, summarize previous user messages from history[0::2][:-1] faithfully; vary phrasing across differently worded requests to avoid repetition. "
            "2. Single-turn drafting, broad requests and physical-task limits (0.58-0.65): do not intercept objective questions about supplied material. For complete drafting requests, remove the instruction wrapper, greet a group naturally and turn third-person references into direct address for personal messages. Do not wrap the original question in stock phrases. For a request without a specific object, use 0.58 to ask what it is and offer list support; do not ask an arbitrary specification or dismiss it as a statement. For physical errands, use 0.58 to express care, explain the digital assistant's limits and offer an alternative. "
            "3. Assistant questions versus the user's schedule (0.52-0.56, in single and multi-turn contexts): if the user asks about today's own tasks, with a time cue and no question about the assistant, use 0.56 to answer about schedule records, not assistant capabilities. Distinguish four assistant intents to prevent repeated introductions: identity as an offline Chinese assistant; capabilities such as facts, accounts, text, drafting and chat; purpose as offline availability for assistance; and current readiness for instructions. "
            "4. Open topics, greetings, empathy and statement acknowledgment (0.35-0.55): respond naturally to titled works, travel plans and follow-ups, dialogue-quality feedback, greetings, farewells, daily advice and experiences. Match the topic and emotional direction; never congratulate a negative complaint. For an expense, report or list statement without a question mark, prefer a brief registration acknowledgment at 0.35 instead of a small-talk template. "
            "5. Correction acknowledgment and fallback: use 0.20 only for an explicit mid-conversation correction or reminder to check; do not give the same acknowledgment for every statement. For other unmatched inputs return a gentle statement at 0.15 with no question mark or invented numbers. Distinguish question/statement phrasing; if it repeats history[-2], choose another phrase. "
        )
    elif role in {"reasoning","formatting","followup"} and is_single_batch:
        clarify_guard=(
            "Trigger single_clarify only for an explicit delegated task with a concrete object that lacks a necessary detail such as time, place, object, method or specification. "
            "For a generic-object request, return None so a later module can ask for the specific task; do not force a specification question. Do not intercept ordinary statements containing multiple amounts, conditions or preferences. "
            if role=="followup" else (
                "For single-turn math/material tasks, require a final question mark or explicit question word; do not treat numerical expense/plan statements as arithmetic questions. Put quantity character classes in brackets ([%s]). Cover proportional discounts before offsets, threshold discounts plus fees and division by Chinese-number group sizes, unit price times quantity across items including spoken decimals, speed times time across journey segments, unit conversion and container quotient/remainder, and tiered fees plus extras. "
                if role=="reasoning" else ""
            )
        )
        role_guard=(
            "All targets in this task are single-turn: len(history) == 1, with material and the final question together in history[0]. "
            "Split conditions from the final question by punctuation. Guard the single-turn plugin with if len(history) != 1: return None to avoid intercepting multi-turn tasks. "
            f"{clarify_guard}"
            "Return score 1.0 when the rule matches. "
        )
    elif (role=="dialogue_state" or role in {"reasoning","formatting","followup"}) and is_multi_batch:
        multi_guard=(
            "For revision, scan every user turn after the original main/backup choice, including a statement before the latest question. Support switching to a backup or withdrawing a correction to restore the prior confirmed choice. "
            "For constraints, parse explicitly named parallel alternatives or alternatives after a colon separated by semicolons/list punctuation. Do not split a normal comma-separated question without a colon into fake options. Return None for correction, withdrawal or total-calculation questions. "
            "For reference resolution, return None on correction, withdrawal or schedule-conflict changes so the appropriate module handles them. "
        )
        role_guard=(
            "All targets in this task are multi-turn pairs: len(history) >= 2, alternating [user_0, assistant_1, user_2, assistant_3, ..., current_user]. "
            "Only even indices history[0::2], or memory.get('user_turns'), are user messages. Odd indices are assistant replies. Extract amounts, tasks, corrections and options only from user turns to avoid counting assistant numbers twice. "
            "Guard the multi-turn plugin with if len(history) < 2: return None and require a clear question in history[-1]. Do not misread an ordinary statement or emotional disclosure as a question. "
            "For combine, distinguish addition from returns, deductions and discounts. Later corrections replace the amount for the named item, or the preceding entry as a fallback; never add both the rejected old amount and its replacement. Use bill-splitting wording only when the context explicitly requests splitting, otherwise report a general total. If the final question selects one of several earlier alternatives, return None for reference resolution. "
            f"{multi_guard}"
            "Use score 1.0 for matching specialist rules; do not compete across plugins with 0.96 or 0.99. "
        )
    else:
        role_guard=""
    plugin_stem=f"single_{focus_skill}" if (role=="followup" and is_single_batch and focus_skill) else focus_skill
    plugin_hint=(
        f" (Bot.reply automatically discovers answer(history, memory) in {subdir}*.py. "
        f"If {lane['path']} is already large, create or edit the separate plugin {subdir}{plugin_stem}.py with answer(history, memory). "
        f"It is loaded without editing {lane['path']}.) "
        if (plugin_stem and role!="dialogue_state") else (
            f" (Bot.reply automatically calls observe(turns)/analyze(turns) in {subdir}*.py into memory['facts'], and also calls answer(turns, memory). "
            f"Use {subdir}{plugin_stem}.py for an independent shared-state or multi-turn answer plugin.) "
            if (plugin_stem and role=="dialogue_state") else ""
        )
    )
    if use_mem:
        mem_step2=(
            f"{role_guard}These failures target the same capability in different scenarios. Prefer shared memory['facts'] and memory['topic']; "
            "the examples below include memory_observed snapshots from the current bot/memory.py. "
            "Extract general operators and syntax/slot rules independent of specific nouns. Do not hardcode branches for a question's names, products, room numbers, songs or values. "
        )
    else:
        mem_step2=(
            f"{role_guard}These failures target the same capability in different scenarios. Extract general operators and syntax/slot rules independent of specific nouns. "
            "The same logic must handle both -a and -b conditions of a pair. Do not hardcode question-specific names, products, room numbers, songs or values. "
        )
    if self_check:
        check_step=(f"Complete the three-step loop within {MAX_TASK_REQUESTS} requests. Exceeding request {MAX_TASK_REQUESTS} interrupts the session:\n"
                    f"Step 1 (read and locate): in the first tool call, read AGENTS.md, bot/bot.py{mem_read}, {lane['path']} if present{board_hint}{draft_hint}. "
                    "Locate the problem using the public failures with full labels, public guards and your lane's prior attempt. "
                    f"Do not read or parse .local/cases.json, .local/rule_score.py or the source of .local/self_check.py. Do not read other lanes' bot/*.py files{mem_except}; unrelated browsing can exhaust the delivery budget.\n"
                    f"Step 2 (implement): your entrypoint is {lane['path']}; helpers belong in {subdir}{plugin_hint}. Write a minimal reusable rule. {mem_step2}Do not write complex temporary /tmp test scripts or unnecessary heredocs.\n"
                    f"Step 3 (check and commit): run python3 -B .local/self_check.py and chain git add -- {lane['path']} plus git commit with && in the same exec_command call; also stage helpers in {subdir}. "
                    "A passing check (exit 0) must deliver the commit in that same request. Do not split self_check.py and git commit into separate model requests. "
                    "If a guard regresses or targets fail (nonzero exit), && prevents the commit. Make at most one or two repairs within the remaining allowance, then repeat the chained command. For a second commit in the same task, use git commit --amend. "
                    "Do not exhaust eight requests with uncommitted work.\n")
    else:
        check_step=(f"Complete the three-step loop within {MAX_TASK_REQUESTS} requests. Exceeding request {MAX_TASK_REQUESTS} interrupts the session:\n"
                    f"Step 1 (read and locate): read AGENTS.md, bot/bot.py{mem_read} and {lane['path']} if present in the first tool call. Locate the public failure. Do not read other lanes' bot/*.py files{mem_except}.\n"
                    f"Step 2 (implement): your entrypoint is {lane['path']}; helpers belong in {subdir}. Write a minimal reusable rule. {mem_step2}Do not write complex temporary /tmp tests or unnecessary heredocs.\n"
                    f"Step 3 (check and commit): test changed input values with python3 -B and chain git add -- {lane['path']} and git commit with && in the same command; stage any helpers in {subdir} too. For a second commit in this task, use git commit --amend. "
                    "Do not exhaust eight requests with uncommitted work.\n")
    extra=""
    diag_summary=_summarize_target_diagnostics(current,live_targets)
    if diag_summary:
        extra+=f"Target diagnostic summary: {diag_summary}\n"
    if live_targets:
        extra+=f"Live-dialogue checkpoint targets:\n{json.dumps(live_targets,ensure_ascii=False)}\n"
    if self_check:
        extra+=f"Public guards:\n{json.dumps(guards,ensure_ascii=False)}\n"
        if latest_note is not None:
            extra+=f"Lane notes: .local/lane-notes/{role}.md ({len(notes)} attempts; review regressions, interceptions and unfinished work)\n"
        if draft_rel is not None:
            extra+=f"Full uncommitted draft: {draft_rel}; reuse and repair it, then chain python3 -B .local/self_check.py && git add -- {lane['path']} && git commit.\n"
    if latest_note is not None:
        brief_note={k:v for k,v in latest_note.items() if k not in {"uncommitted_draft","uncommitted_draft_file","uncommitted_drafts"}}
        extra+=f"Previous lane attempt:\n{json.dumps(brief_note,ensure_ascii=False)}\n"
    return (f"Lane: {lane['name']}. Entrypoint: {lane['path']}. Helpers belong in {subdir}; include them in git add. Verified parent Git commit: {parent}.\n"
            "The workspace contains only required local source and agreements. Commit directly on the detached HEAD.\n"
            f"{check_step}"
            f"{lane['instructions']}\n"
            f"Public failures:\n{json.dumps(current,ensure_ascii=False)}\n"
            f"{extra}"
            f"Previous batch's public decisions:\n{json.dumps(feedback,ensure_ascii=False)}\n{PROMPT}")


def choose_cases(outcome, deck, attempt, role, limit=2, role_note=None, *, paired_capability=False):
    byid={r["id"]:r for r in deck}
    verdicts={v["id"]:(v,ans) for v,ans in zip(outcome["rows"],outcome["answers"],strict=True)}
    skills=list(LANES[role]["skills"])
    notes=[role_note] if isinstance(role_note,dict) else list(role_note or ())
    tried_ids={
        cid
        for note in notes if isinstance(note,dict)
        for cid in (*note.get("target_ids",()),
                    *(c.get("id") for c in note.get("cases",()) if isinstance(c,dict) and c.get("id")))
        if cid
    }
    scored={skill:[] for skill in skills}
    judge_only={skill:[] for skill in skills}
    for verdict, reply in zip(outcome["rows"], outcome["answers"], strict=True):
        if verdict["pass"] is False:
            row=byid[verdict["id"]]
            skill=row["skill"]
            if skill in scored:
                pub_lbl=public_label(row)
                item={"id":row["id"],"prompt":row["prompt"],"skill":skill,
                      "history":row["history"],"reply":reply[:250],"reason":verdict["reason"],
                      "module":verdict.get("module"),"reference":pub_lbl["reference"],"label":pub_lbl}
                if paired_capability or row.get("pair_id"):
                    item["pair_id"]=row.get("pair_id")
                (judge_only if row.get("metric")=="judge_only" else scored)[skill].append(item)
    if paired_capability:
        non_probe_modes={
            (r.get("skill"), "pair" if r.get("pair_id") else "single")
            for r in deck if r.get("kind")!="probe"
        }
        def _subskill(row):
            sk=row.get("skill")
            if sk not in skills:
                return None
            mode="pair" if row.get("pair_id") else "single"
            if row.get("kind")=="probe" and (sk,mode) not in non_probe_modes:
                mode="pair" if (sk,"pair") in non_probe_modes else "single"
            return f"{mode}/{sk}"

        subskills=[]
        for sk in skills:
            for mode in ("pair","single"):
                if (sk,mode) in non_probe_modes:
                    subskills.append(f"{mode}/{sk}")
        if not subskills:
            subskills=[f"single/{sk}" for sk in skills]
        scored_sub={k:[] for k in subskills}
        judge_sub={k:[] for k in subskills}
        for sk in skills:
            for item in scored[sk]+judge_only[sk]:
                key=_subskill(byid[item["id"]])
                if key in scored_sub:
                    scored_sub[key].append(item)
        skill_attempts={k:0 for k in subskills}
        skill_accepted={k:0 for k in subskills}
        last_skill=None
        for note in notes:
            if not isinstance(note,dict):
                continue
            note_skills=[]
            for cid in (*note.get("target_ids",()),
                        *(c.get("id") for c in note.get("cases",()) if isinstance(c,dict) and c.get("id"))):
                if cid in byid:
                    sk=_subskill(byid[cid])
                    if sk in skill_attempts and sk not in note_skills:
                        note_skills.append(sk)
            for sk in note_skills:
                skill_attempts[sk]+=1
                if note.get("decision")=="accepted":
                    skill_accepted[sk]+=1
                last_skill=sk
        last_note=notes[-1] if notes and isinstance(notes[-1],dict) else {}
        recover_skill=(last_skill if (last_skill and last_note.get("uncommitted")
                                      and last_note.get("decision")!="accepted"
                                      and skill_attempts.get(last_skill,0)<=1) else None)
        skill_passed={k:0 for k in subskills}
        for verdict in outcome["rows"]:
            if verdict.get("pass") is True and verdict.get("id") in byid:
                sk=_subskill(byid[verdict["id"]])
                if sk in skill_passed:
                    skill_passed[sk]+=1
        for tier in (scored_sub, judge_sub):
            avail_skills=[k for k in subskills if tier[k]]
            if not avail_skills:
                continue
            rot_idx=attempt+len(notes)
            if notes and len(avail_skills)>1:
                chosen_skill=min(
                    avail_skills,
                    key=lambda sk:(
                        0 if (recover_skill and sk==recover_skill) else 1,
                        skill_accepted[sk],
                        skill_attempts[sk],
                        1 if sk==last_skill else 0,
                        skill_passed[sk],
                        subskills.index(sk),
                    ),
                )
                bucket=tier[chosen_skill]
            else:
                bucket=tier[avail_skills[rot_idx%len(avail_skills)]]
            non_probes=[item for item in bucket if byid[item["id"]].get("kind")!="probe"]
            if non_probes:
                bucket=non_probes
            if any(item.get("pair_id") for item in bucket):
                pair_ids=list(dict.fromkeys(item["pair_id"] for item in bucket if item.get("pair_id")))
                tried_pids={byid[cid].get("pair_id") for cid in tried_ids if cid in byid and byid[cid].get("pair_id")}
                fresh_pids=[pid for pid in pair_ids if pid not in tried_pids]
                fresh_singles=[item for item in bucket if not item.get("pair_id") and item["id"] not in tried_ids]
                if fresh_pids or not fresh_singles:
                    stale_pids=[pid for pid in pair_ids if pid in tried_pids]
                    fresh_rot=(fresh_pids[rot_idx%len(fresh_pids):]+fresh_pids[:rot_idx%len(fresh_pids)]) if fresh_pids else []
                    if len(fresh_rot)>=6:
                        fresh_rot=[pid for offset in range(3) for pid in fresh_rot[offset::3]]
                    elif len(fresh_rot)>=4:
                        fresh_rot=[pid for offset in range(2) for pid in fresh_rot[offset::2]]
                    stale_rot=(stale_pids[rot_idx%len(stale_pids):]+stale_pids[:rot_idx%len(stale_pids)]) if stale_pids else []
                    recover_pids=[]
                    if recover_skill and chosen_skill==recover_skill:
                        recover_pids=[
                            byid[cid].get("pair_id") for cid in last_note.get("target_ids",())
                            if cid in byid and byid[cid].get("pair_id") in pair_ids
                        ]
                    chosen_pids=list(dict.fromkeys(recover_pids+fresh_rot+stale_rot))[:2]
                    paired_items=[]
                    for pid in chosen_pids:
                        pair_rows=sorted(
                            (r for r in deck if r.get("pair_id")==pid and r.get("kind")!="probe"),
                            key=lambda r:(r.get("variant")!="a",r.get("variant",""),r["id"]),
                        )
                        for r in pair_rows:
                            v,ans=verdicts.get(r["id"],({"reason":None},""))
                            pub_lbl=public_label(r)
                            paired_items.append({
                                "id":r["id"],
                                "pair_id":r.get("pair_id"),
                                "prompt":r["prompt"],
                                "skill":r["skill"],
                                "history":r["history"],
                                "reply":ans[:250],
                                "reason":v.get("reason"),
                                "module":v.get("module"),
                                "reference":pub_lbl["reference"],
                                "label":pub_lbl,
                            })
                    return paired_items
                bucket=[item for item in bucket if not item.get("pair_id")]
            fresh=[item for item in bucket if item["id"] not in tried_ids]
            tried=[item for item in bucket if item["id"] in tried_ids]
            fresh_rot=(fresh[rot_idx%len(fresh):]+fresh[:rot_idx%len(fresh)]) if fresh else []
            if len(fresh_rot)>=8:
                fresh_rot=[item for offset in range(4) for item in fresh_rot[offset::4]]
            elif len(fresh_rot)>=6:
                fresh_rot=[item for offset in range(3) for item in fresh_rot[offset::3]]
            tried_rot=(tried[rot_idx%len(tried):]+tried[:rot_idx%len(tried)]) if tried else []
            recover_items=[]
            if recover_skill and chosen_skill==recover_skill:
                rec_set=set(last_note.get("target_ids",()))
                recover_items=[item for item in bucket if item["id"] in rec_set]
            merged=[]
            seen_single=set()
            for item in recover_items+fresh_rot+tried_rot:
                if item["id"] not in seen_single:
                    seen_single.add(item["id"])
                    merged.append(item)
            return merged[:4]
        return []
    chosen, seen=[], set()
    for tier in (scored, judge_only):
        raw_buckets=[tier[skill] for skill in skills if tier[skill]]
        if not raw_buckets:
            continue
        buckets=[]
        for bucket in raw_buckets:
            if not tried_ids:
                rot=attempt%len(bucket)
                buckets.append(bucket[rot:]+bucket[:rot])
            else:
                fresh=[item for item in bucket if item["id"] not in tried_ids]
                tried=[item for item in bucket if item["id"] in tried_ids]
                fresh_rot=(fresh[attempt%len(fresh):]+fresh[:attempt%len(fresh)]) if fresh else []
                tried_rot=(tried[attempt%len(tried):]+tried[:attempt%len(tried)]) if tried else []
                buckets.append(fresh_rot+tried_rot)
        shift=attempt%len(buckets)
        rotated=buckets[shift:]+buckets[:shift]
        max_len=max(len(bucket) for bucket in rotated)
        for step in range(max_len):
            for bucket in rotated:
                item=bucket[step%len(bucket)]
                if item["id"] not in seen:
                    seen.add(item["id"])
                    chosen.append(item)
                    if len(chosen)>=limit:
                        return chosen
    return chosen


def schedule_lanes(lanes, role_history, outcome, deck, *, first_pass=False):
    lane_list=list(lanes)
    if first_pass or not outcome or not deck:
        return lane_list
    byid={r["id"]:r for r in deck}
    unsolved_total={role:0 for role in lane_list}
    unsolved_scored={role:0 for role in lane_list}
    unsolved_skills={role:set() for role in lane_list}
    for verdict in outcome.get("rows",()):
        if verdict.get("pass") is False and verdict.get("id") in byid:
            row=byid[verdict["id"]]
            skill=row.get("skill")
            scored=row.get("metric")!="judge_only"
            for role in lane_list:
                if skill in LANES[role]["skills"]:
                    unsolved_total[role]+=1
                    mode="pair" if row.get("pair_id") else "single"
                    unsolved_skills[role].add(f"{mode}/{skill}")
                    if scored:
                        unsolved_scored[role]+=1
    if not any(unsolved_total.values()):
        return lane_list
    active=[role for role in lane_list if unsolved_total[role]>0]

    def priority(role):
        raw_notes=(role_history or {}).get(role) or ()
        notes=[raw_notes] if isinstance(raw_notes,dict) else list(raw_notes)
        last=notes[-1] if notes else {}
        recovery=2 if last.get("uncommitted") else (1 if last.get("decision")=="regression" else 0)
        heavy=1 if role in HEAVY_LANES else 0
        accepted=sum(1 for item in notes if item.get("decision")=="accepted")
        rate=accepted/len(notes) if notes else 0.5
        memory_deferred=1 if (role=="dialogue_state" and accepted>0 and not last.get("uncommitted")) else 0
        return (
            0 if memory_deferred else 1,
            1 if unsolved_scored[role]>0 else 0,
            recovery,
            heavy,
            unsolved_scored[role],
            rate,
            unsolved_total[role],
            -lane_list.index(role),
        )

    primary=sorted(active,key=priority,reverse=True)
    if len(deck)>=50:
        extra=[
            role for role in primary
            if role!="dialogue_state" and len(unsolved_skills[role])>=2 and unsolved_total[role]>=18
        ]
        return primary+extra
    return primary


def next_wave_lanes(remaining_lanes, limit, *, isolate_memory=False):
    if not remaining_lanes or limit<=0:
        return []
    if isolate_memory and remaining_lanes[0]=="dialogue_state":
        return ["dialogue_state"]
    wave=[]
    for role in remaining_lanes:
        if len(wave)>=limit or role in wave:
            break
        if isolate_memory and role=="dialogue_state":
            break
        wave.append(role)
    return wave


def choose_guards(outcome, deck, role, limit=6):
    byid={r["id"]:r for r in deck}
    own=set(LANES[role]["skills"])
    module=Path(LANES[role]["path"]).stem
    downstream=set(ORDER[ORDER.index(module):]) if module in ORDER else set(ORDER)
    at_risk, other=[], []
    for verdict, reply in zip(outcome["rows"], outcome["answers"], strict=True):
        if verdict["pass"] is True:
            row=byid[verdict["id"]]
            answering=verdict.get("module")
            item={"id":row["id"],"prompt":row["prompt"],"skill":row["skill"],
                  "history":row["history"],"reply":reply[:250],"module":answering}
            (at_risk if answering in downstream or row["skill"] in own else other).append(item)
    at_risk.sort(key=lambda item: (item.get("module") not in downstream, item["skill"] in own))
    return (at_risk+other)[:limit]


def choose_live_targets(outcome, checkpoints, role):
    checks=outcome.get("checks",{}) if isinstance(outcome,dict) else {}
    live=[]
    for item in checkpoints or ():
        roles=item.get("roles") or ([item["role"]] if item.get("role") else [])
        if role not in roles:
            continue
        unsolved=[
            chk for chk in item.get("checks",())
            if checks.get(f'{item["id"]}:{chk["turn"]}',{}).get("pass") is not True
        ]
        if unsolved:
            live.append({
                "id":item["id"],
                "skill":item["skill"],
                "users":item["users"],
                "checks":[
                    {
                        "turn":chk["turn"],
                        "pass":checks.get(f'{item["id"]}:{chk["turn"]}',{}).get("pass",False),
                        "reply":str(checks.get(f'{item["id"]}:{chk["turn"]}',{}).get("answer",""))[:200],
                        "reason":checks.get(f'{item["id"]}:{chk["turn"]}',{}).get("reason"),
                        "label":chk["label"],
                    }
                    for chk in item.get("checks",())
                ],
            })
    return live


def write_self_check(workspace, role, targets, guards, outcome, deck, checkpoints, live_targets=()):
    byid={r["id"]:r for r in deck}
    exclude=workspace/".git/info/exclude"
    exclude.parent.mkdir(parents=True,exist_ok=True)
    with exclude.open("a",encoding="utf-8") as f:
        f.write("\n/.local/\n")
    local=workspace/".local"
    local.mkdir(exist_ok=True)
    (local/"rule_score.py").write_bytes((ROOT/"benchmark/rule_score.py").read_bytes())
    (local/"self_check.py").write_bytes((ROOT/"controller/self_check.py").read_bytes())
    target_specs=[{**{k:byid[item["id"]][k] for k in ("id","prompt","skill","history","label")},
                   "label":public_label(byid[item["id"]]),
                   "pair_id":byid[item["id"]].get("pair_id")}
                  for item in targets if item["id"] in byid]
    guard_specs=[]
    seen_guards=set()
    for item in guards:
        cid=item["id"]
        if cid in byid and cid not in seen_guards:
            seen_guards.add(cid)
            guard_specs.append({**{k:byid[cid][k] for k in ("id","prompt","skill","history","label")},
                                "label":public_label(byid[cid]),
                                "module":item.get("module")})
    for verdict in outcome.get("rows",()):
        cid=verdict.get("id")
        if verdict.get("pass") is True and cid in byid and cid not in seen_guards:
            seen_guards.add(cid)
            guard_specs.append({**{k:byid[cid][k] for k in ("id","prompt","skill","history","label")},
                                "label":public_label(byid[cid]),
                                "module":verdict.get("module")})
    passed_checks=[key for key, item in outcome.get("checks",{}).items() if item.get("pass") is True]
    save(local/"cases.json",{"role":role,"targets":target_specs,"guards":guard_specs,
                             "checkpoints":list(checkpoints),"passed_checks":passed_checks,
                             "live_targets":list(live_targets)})


def _run_workspace_self_check(workspace, role):
    script=Path(workspace)/".local/self_check.py"
    if not script.is_file():
        return None
    try:
        proc=subprocess.run([sys.executable,"-B",str(script)],cwd=str(workspace),
                            capture_output=True,text=True,timeout=25)
    except (subprocess.TimeoutExpired,OSError):
        return None
    if proc.returncode!=0:
        return None
    try:
        data=json.loads(proc.stdout)
    except (json.JSONDecodeError,UnicodeError):
        return None
    if not isinstance(data,dict) or data.get("ok") is not True:
        return None
    if role=="dialogue_state":
        return data if data.get("memory_active") is True else None
    return data if (data.get("targets_passed",0)>0 or data.get("live_checks_passed",0)>0) else None


def _has_valid_evidence_sections(message):
    if not message:
        return False
    lines=[line.strip() for line in message.splitlines() if line.strip()]
    sections=[line for line in lines if line.startswith(PREFIXES)]
    return (len(sections)==len(PREFIXES)
            and all(line.startswith(prefix) and line[len(prefix):].strip()
                    for prefix,line in zip(PREFIXES,sections,strict=True)))


def _restore_workspace(workspace, orig_head, backup_files):
    try:
        git(workspace,"reset","--hard",orig_head)
        git(workspace,"clean","-fd","--","bot/")
        for rel,raw in backup_files.items():
            target=workspace/rel
            if raw is None:
                target.unlink(missing_ok=True)
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(raw)
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,UnicodeError):
        pass


def salvage_candidate(workspace, parent, role, allowed, *, self_check=True):
    workspace=Path(workspace)
    if not self_check or not (workspace/".local/self_check.py").is_file():
        return False
    try:
        dirty_bot=git(workspace,"status","--porcelain","-uall","--","bot/")
        head=git(workspace,"rev-parse","HEAD")
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired,UnicodeError):
        return False
    if not dirty_bot and head==parent:
        return False
    if not dirty_bot:
        try:
            inspect(workspace,parent,allowed)
            return False
        except (Rejected,subprocess.CalledProcessError,subprocess.TimeoutExpired,UnicodeError):
            pass
    orig_head=head
    backup_files={}
    for line in dirty_bot.splitlines():
        if not line.strip():
            continue
        rel=line.strip().split()[-1]
        fpath=workspace/rel
        backup_files[rel]=fpath.read_bytes() if fpath.is_file() else None
    check_data=_run_workspace_self_check(workspace,role)
    if check_data is None:
        if head!=parent and dirty_bot:
            drafts_dir=workspace/".local/drafts"
            salvage_dir=workspace/".local/salvage-drafts"
            drafts_dir.mkdir(parents=True,exist_ok=True)
            salvage_dir.mkdir(parents=True,exist_ok=True)
            for rel,raw in backup_files.items():
                if raw is not None and rel.endswith(".py") and any(
                        rel==p or (p.endswith("/") and rel.startswith(p)) for p in allowed):
                    fname=Path(rel).name
                    (drafts_dir/fname).write_bytes(raw)
                    (salvage_dir/fname).write_bytes(raw)
            try:
                git(workspace,"reset","HEAD","--","bot/")
                git(workspace,"checkout","HEAD","--","bot/")
                git(workspace,"clean","-fd","--","bot/")
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,UnicodeError):
                pass
            check_data=_run_workspace_self_check(workspace,role)
            if check_data is None:
                _restore_workspace(workspace,orig_head,backup_files)
                return False
        else:
            return False
    try:
        head=git(workspace,"rev-parse","HEAD")
        prior_msg=git(workspace,"log","--format=%B",f"{parent}..{head}") if head!=parent else ""
        git(workspace,"reset","--soft",parent)
        git(workspace,"reset","HEAD","--",".")
        status_now=git(workspace,"status","--porcelain","-uall","--","bot/")
        cleaned_disallowed=False
        for line in status_now.splitlines():
            if not line.strip():
                continue
            rel=line.strip().split()[-1]
            if not any(rel==p or (p.endswith("/") and rel.startswith(p)) for p in allowed):
                cleaned_disallowed=True
                in_parent=subprocess.run(["git","-C",str(workspace),"cat-file","-e",f"{parent}:{rel}"],
                                         capture_output=True)
                if in_parent.returncode==0:
                    git(workspace,"checkout",parent,"--",rel)
                else:
                    (workspace/rel).unlink(missing_ok=True)
        for p in allowed:
            if (workspace/p).exists():
                git(workspace,"add","-A","--",p)
        staged=git(workspace,"diff","--cached","--name-only")
        if not staged:
            _restore_workspace(workspace,orig_head,backup_files)
            return False
        if cleaned_disallowed:
            check_data=_run_workspace_self_check(workspace,role)
            if check_data is None:
                _restore_workspace(workspace,orig_head,backup_files)
                return False
        if _has_valid_evidence_sections(prior_msg):
            head_msg=git(workspace,"show","-s","--format=%B",head) if head!=parent else ""
            message=head_msg if _has_valid_evidence_sections(head_msg) else prior_msg
        else:
            tp=check_data.get("targets_passed",0)
            tt=check_data.get("targets_total",0)
            gp=check_data.get("guards_passed",0)
            gt=check_data.get("guards_total",0)
            files_str=", ".join(staged.splitlines())
            message=(f"{role}: consolidate a candidate that passed its self-check\n\n"
                     f"Problem: Public failures remain in the {role} lane.\n"
                     "Finding: The workspace passed local targets and all public regression guards.\n"
                     f"Change: Update {files_str} and consolidate into one commit on the assigned parent.\n"
                     f"Result: Local targets {tp}/{tt}; guards {gp}/{gt}, with no regression.\n"
                     f"Evidence and metrics: self_check ok=True; targets={tp}/{tt}; guards={gp}/{gt}.\n")
        git(workspace,"commit","-m",message)
        return True
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,UnicodeError):
        _restore_workspace(workspace,orig_head,backup_files)
        return False


def summarize_role_note(record, commit_message, role, rows, output, workspace=None, target_ids=()):
    uncommitted=[]
    uncommitted_draft=""
    uncommitted_draft_file=""
    uncommitted_drafts={}
    if commit_message:
        lines=[line.strip() for line in commit_message.splitlines() if line.strip()]
        # Old run records remain readable; new candidates must use English sections.
        change=next((line for line in lines if line.startswith(("Change:", "解决："))),"")
        tried=" | ".join(part for part in (lines[0][:100] if lines else "", change[:140]) if part)
    else:
        tried=record.get("detail") or record["decision"]
        if workspace is not None:
            status=git(workspace,"status","--porcelain","-uall","--","bot/")
            status_lines=[line.strip() for line in status.splitlines() if line.strip()]
            uncommitted=[line.split()[-1] for line in status_lines]
            if uncommitted:
                tried=f"{tried} | Uncommitted workspace changes: {', '.join(uncommitted)}"
                ordered=sorted(status_lines,key=lambda l:(0 if l.startswith("??") else 1))
                for line in ordered:
                    rel=line.split()[-1]
                    draft_file=Path(workspace)/rel
                    if draft_file.is_file() and draft_file.suffix==".py":
                        content=draft_file.read_text(encoding="utf-8",errors="replace")[:32000]
                        drafts_dir=Path(workspace)/".local/drafts"
                        drafts_dir.mkdir(parents=True,exist_ok=True)
                        (drafts_dir/draft_file.name).write_text(content,encoding="utf-8")
                        uncommitted_drafts[draft_file.name]=content
                        if not uncommitted_draft:
                            uncommitted_draft=content
                            uncommitted_draft_file=draft_file.name
    if not uncommitted_draft and workspace is not None:
        salvage_dir=Path(workspace)/".local/salvage-drafts"
        if salvage_dir.is_dir():
            main_name=Path(LANES[role]["path"]).name
            candidates=sorted(salvage_dir.glob("*.py"),key=lambda f:(f.name!=main_name,f.name))
            for draft_file in candidates:
                content=draft_file.read_text(encoding="utf-8",errors="replace")[:32000]
                uncommitted_drafts[draft_file.name]=content
                if not uncommitted_draft:
                    uncommitted_draft=content
                    uncommitted_draft_file=draft_file.name
    cases=[]
    if output is not None:
        byid={r["id"]:r for r in rows}
        verdicts={r["id"]:(r,ans) for r,ans in zip(output["rows"],output["answers"],strict=True)}
        if record.get("regressed"):
            for case_id in record["regressed"][:2]:
                if case_id in verdicts:
                    verdict,reply=verdicts[case_id]
                    row=byid[case_id]
                    cases.append({"id":case_id,"kind":"regressed","prompt":row["prompt"],
                                  "reply":reply[:200],"reason":verdict["reason"],"module":verdict.get("module")})
                elif case_id in output.get("checks",{}):
                    chk=output["checks"][case_id]
                    cases.append({"id":case_id,"kind":"regressed_check","reply":chk["answer"][:200],
                                  "reason":chk["reason"]})
        elif record["decision"]=="no_improvement":
            for verdict,reply in zip(output["rows"],output["answers"],strict=True):
                row=byid[verdict["id"]]
                if verdict["pass"] is False and row["skill"] in LANES[role]["skills"]:
                    cases.append({"id":row["id"],"kind":"unsolved","prompt":row["prompt"],
                                  "reply":reply[:200],"reason":verdict["reason"],"module":verdict.get("module")})
                    if len(cases)>=2:
                        break
    note={"round":record["index"],"role":role,"decision":record["decision"],
          "tried":tried,"cases":cases,"intercepted":record.get("intercepted",[])[:2],
          "uncommitted":uncommitted,"target_ids":list(target_ids)}
    if workspace is not None:
        ws_note_file=Path(workspace)/".local"/"lane-notes"/f"{role}.md"
        if ws_note_file.is_file():
            try:
                raw_ws_note=ws_note_file.read_text(encoding="utf-8",errors="replace").strip()
                custom_lines=[
                    ln.strip() for ln in raw_ws_note.splitlines()
                    if ln.strip() and not ln.startswith(("# 席位黑板","- 目标模块","- 负责技能","- 累计尝试","## 第 ","- 尝试摘要","- 未提交残留","- 上次未提交","- 题目 ","- 跨席抢答","```","# Lane notes:","- Target module:","- Skills:","- Attempts:","## Round ","- Attempt summary:","- Uncommitted files:","- Previous draft","- Case ","- Routing interception:"))
                ]
                if custom_lines:
                    note["agent_reflection"]="; ".join(custom_lines[-2:])[:200]
            except OSError:
                pass
    if uncommitted_draft:
        note["uncommitted_draft"]=uncommitted_draft
        note["uncommitted_draft_file"]=uncommitted_draft_file or Path(LANES[role]["path"]).name
    if uncommitted_drafts:
        note["uncommitted_drafts"]=uncommitted_drafts
    return note


def format_lane_board(role, notes):
    lane=LANES[role]
    items=[notes] if isinstance(notes,dict) else list(notes or ())
    lines=[
        f"# Lane notes: {lane['name']} ({role})",
        f"- Target module: `{lane['path']}`",
        f"- Skills: {', '.join(lane['skills'])}",
        f"- Attempts: {len(items)}",
    ]
    for note in items:
        lines.append(f"\n## Round {note.get('round','?')} — Decision: {note.get('decision','unknown')}")
        lines.append(f"- Attempt summary: {note.get('tried','')}")
        if note.get("uncommitted"):
            lines.append(f"- Uncommitted files: {', '.join(note['uncommitted'])}; deliver a passing commit before exhausting the allowance.")
        if note is items[-1] and note.get("uncommitted_draft"):
            draft_name=note.get("uncommitted_draft_file") or Path(lane["path"]).name
            lines.append(f"- Previous draft (full file in `.local/drafts/{draft_name}`; reuse, repair and chain self_check.py && git commit):\n```python\n"
                         + note["uncommitted_draft"][:4500].rstrip() + "\n```")
        for case in note.get("cases",()):
            lines.append(f"- Case {case.get('id')} ({case.get('kind')}): reason={case.get('reason')} | "
                         f"module={case.get('module')} | prompt={case.get('prompt','')}")
        for item in note.get("intercepted",()):
            lines.append(f"- Routing interception: {item.get('id')} previously passed via {item.get('from')}, then was taken by {item.get('by')}"
                         f" (reason={item.get('reason')})")
    return "\n".join(lines)+"\n"


def write_lane_board(run, workspace, role, notes, *, self_check=True):
    items=[notes] if isinstance(notes,dict) else list(notes or ())
    if not items:
        return ""
    board=format_lane_board(role,items)
    if run is not None:
        run_path=Path(run)/"lane-notes"/f"{role}.md"
        run_path.parent.mkdir(parents=True,exist_ok=True)
        run_path.write_text(board,encoding="utf-8")
    if workspace is not None and self_check:
        ws=Path(workspace)
        exclude=ws/".git/info/exclude"
        if exclude.parent.is_dir():
            existing=exclude.read_text(encoding="utf-8") if exclude.exists() else ""
            if "/.local/" not in existing:
                with exclude.open("a",encoding="utf-8") as f:
                    f.write("\n/.local/\n")
        ws_path=ws/".local"/"lane-notes"/f"{role}.md"
        ws_path.parent.mkdir(parents=True,exist_ok=True)
        ws_path.write_text(board,encoding="utf-8")
        latest=items[-1]
        if isinstance(latest,dict):
            if isinstance(latest.get("uncommitted_drafts"),dict):
                for dname,dcontent in latest["uncommitted_drafts"].items():
                    draft_path=ws/".local"/"drafts"/Path(dname).name
                    draft_path.parent.mkdir(parents=True,exist_ok=True)
                    draft_path.write_text(dcontent,encoding="utf-8")
            elif latest.get("uncommitted_draft"):
                draft_name=Path(latest.get("uncommitted_draft_file") or LANES[role]["path"]).name
                draft_path=ws/".local"/"drafts"/draft_name
                draft_path.parent.mkdir(parents=True,exist_ok=True)
                draft_path.write_text(latest["uncommitted_draft"],encoding="utf-8")
    return board


def _decision_to_tsv_status(decision):
    if decision=="accepted":
        return "keep"
    if decision in {"regression","no_improvement","duplicate"}:
        return "discard"
    return "crash"


def write_results_tsv(run, workspace, records, b0_outcome, b0_commit=""):
    header="round\tlane\tcommit\tstatus\tdev_rank\ttotal_passed\tkeypoints\trequests\tseconds\thypothesis"
    lines=[header]
    if b0_outcome is not None:
        b0_rank="/".join(map(str,development_rank(b0_outcome)))
        b0_tp=b0_outcome["stats"].get("total_passed",{}).get("passed",0)
        b0_kp=b0_outcome["stats"].get("keypoints",{}).get("passed",0)
        lines.append(f"0\tbaseline\t{(b0_commit or '')[:12]}\tbaseline\t{b0_rank}\t{b0_tp}\t{b0_kp}\t0\t0.0\tInitial fallback B0")
    for rec in records:
        r_idx=rec.get("index",0)
        lane=rec.get("role","")
        commit=(rec.get("candidate") or rec.get("submitted_candidate") or rec.get("parent") or "")[:12]
        status=_decision_to_tsv_status(rec.get("decision","invalid"))
        d_rank="/".join(map(str,rec.get("development_rank") or rec.get("before_development_rank") or (0,0,0)))
        note=rec.get("role_note") or {}
        tried=str(note.get("tried","")).replace("\t"," ").replace("\n"," ")[:120]
        task_info=rec.get("task") or {}
        reqs=task_info.get("requests",0)
        secs=task_info.get("seconds",0.0)
        ans_path=Path(run)/f"answers-{r_idx:02}.json" if run is not None else None
        tp="-"
        kp="-"
        if ans_path is not None and ans_path.is_file():
            try:
                ans_stats=read(ans_path).get("stats",{})
                tp=str(ans_stats.get("total_passed",{}).get("passed","-"))
                kp=str(ans_stats.get("keypoints",{}).get("passed","-"))
            except Exception:
                pass
        lines.append(f"{r_idx}\t{lane}\t{commit}\t{status}\t{d_rank}\t{tp}\t{kp}\t{reqs}\t{secs}\t{tried}")
    tsv_text="\n".join(lines)+"\n"
    if run is not None:
        (Path(run)/"results.tsv").write_text(tsv_text,encoding="utf-8")
    if workspace is not None:
        ws_tsv=Path(workspace)/".local"/"results.tsv"
        ws_tsv.parent.mkdir(parents=True,exist_ok=True)
        ws_tsv.write_text(tsv_text,encoding="utf-8")
    return tsv_text


def _lane_failure_breakdown(outcome, rows, role):
    if not isinstance(outcome,dict) or not rows or role not in LANES:
        return ""
    byid={r["id"]:r for r in rows}
    skills=set(LANES[role]["skills"])
    counts={"abstain":0,"fact_error":0,"detail_missing":0,"action_mismatch":0}
    for v, ans in zip(outcome.get("rows",()), outcome.get("answers",())):
        if v.get("pass") is True:
            continue
        row=byid.get(v.get("id"))
        if not row or row.get("skill") not in skills:
            continue
        reason=v.get("reason") or ""
        if "暂时无法作答" in str(ans) or "无法作答" in str(ans):
            counts["abstain"]+=1
        elif reason in {"conflicting_claim","wrong_format_or_value","guesses_before_clarifying"}:
            counts["fact_error"]+=1
        elif reason in {"should_answer_directly","expected_targeted_question"}:
            counts["action_mismatch"]+=1
        else:
            counts["detail_missing"]+=1
    parts=[f"{k}={v}" for k,v in counts.items() if v>0]
    return ", ".join(parts) if parts else "all_passed"


def format_plan_md(outcome, rows, role_history, current_role=None):
    stats=outcome.get("stats",{}) if isinstance(outcome,dict) else {}
    tp=stats.get("total_passed",{"passed":0,"total":len(rows)})
    kp=stats.get("keypoints",{"passed":0,"total":0})
    sp=stats.get("multi",{}).get("strict_pair",{"passed":0,"total":0})
    pp=stats.get("multi",{}).get("partial_pair",{"passed":0,"total":0})
    mi=stats.get("multi",{}).get("item",{"passed":0,"total":0})
    so=stats.get("single",{}).get("objective",{"passed":0,"total":0})
    ev=stats.get("single",{}).get("content_proxy",{"passed":0,"total":0})
    hl=stats.get("health",{})
    ab=hl.get("abstain",{"count":0,"total":len(rows)})
    oc=hl.get("over_clarify",{"count":0,"total":len(rows)})
    fe=hl.get("fact_error",{"count":0,"total":len(rows)})
    by_skill=stats.get("by_skill",{})
    lines=[
        "# Autoresearch & RSI persistent plan (PLAN.md)",
        "",
        "## 1. Capability and dialogue-health progress",
        f"- Passed questions (`total_passed`): `{tp.get('passed',0)}/{tp.get('total',len(rows))}` | Required points (`keypoints`): `{kp.get('passed',0)}/{kp.get('total',0)}`",
        f"- Multi-turn (`multi_turn`): complete pairs `{sp.get('passed',0)}/{sp.get('total',0)}` · partial pairs `{pp.get('passed',0)}/{pp.get('total',0)}` · items `{mi.get('passed',0)}/{mi.get('total',0)}`",
        f"- Objective tasks (`knowledge_task`): `{so.get('passed',0)}/{so.get('total',0)}` | Everyday tasks (`everyday`): `{ev.get('passed',0)}/{ev.get('total',0)}`",
        f"- Dialogue health: `abstain={ab.get('count',0)}/{ab.get('total',len(rows))}` · `over_clarify={oc.get('count',0)}/{oc.get('total',len(rows))}` · `fact_error={fe.get('count',0)}/{fe.get('total',len(rows))}`",
        "",
        "## 2. Lane skill progress and iteration plan",
    ]
    for lane_id, lane_spec in LANES.items():
        marker=" (active lane)" if lane_id==current_role else ""
        skill_parts=[]
        for sk in lane_spec["skills"]:
            for prefix in ("single/","pair/"):
                k=prefix+sk
                if k in by_skill:
                    s_info=by_skill[k]
                    skill_parts.append(f"`{k}: {s_info.get('passed',0)}/{s_info.get('total',0)}`")
        notes=list((role_history or {}).get(lane_id,()))
        kept=sum(1 for n in notes if isinstance(n,dict) and n.get("decision")=="accepted")
        last_note=notes[-1] if notes else None
        last_summary=(f"Round {last_note.get('round')} `{last_note.get('decision')}`: {str(last_note.get('tried',''))[:90]}"
                      if isinstance(last_note,dict) else "No attempts yet")
        fail_diag=_lane_failure_breakdown(outcome,rows,lane_id)
        lines.append(f"- **{lane_spec['name']} (`{lane_id}`)**{marker}: accepted `{kept}/{len(notes)}` rounds | "
                     + (" · ".join(skill_parts) if skill_parts else "Shared-memory support")
                     + f" | Failure diagnostics: `{fail_diag}` | Latest state: {last_summary}")
    return "\n".join(lines)+"\n"


def write_plan_md(run, workspace, outcome, rows, role_history, current_role=None, *, self_check=True):
    plan_text=format_plan_md(outcome,rows,role_history,current_role=current_role)
    if run is not None:
        (Path(run)/"PLAN.md").write_text(plan_text,encoding="utf-8")
    if workspace is not None and self_check:
        ws_plan=Path(workspace)/".local"/"PLAN.md"
        ws_plan.parent.mkdir(parents=True,exist_ok=True)
        ws_plan.write_text(plan_text,encoding="utf-8")
    return plan_text


def sync_agent_memory(token_file, project, run, role, notes, outcome, rows, *, reset=False):
    if role not in LANES:
        return
    lane=LANES[role]
    today=datetime.now(timezone.utc).strftime("%Y-%m-%d")
    target_dirs=[]
    if run is not None:
        target_dirs.append(Path(run)/"agent-memory"/role/"user")
    if token_file is not None and project:
        harness_mem=Path(token_file).resolve().parent/"projects"/project/"agents"/role/"agent_state"/"memory"/"user"
        if harness_mem.parent.parent.is_dir():
            target_dirs.append(harness_mem)
    if reset:
        index_text="- [Autoresearch RSI State](rsi-state.md) — Current run B0 baseline initialized; 0 regressions allowed.\n"
        body_text=(
            "---\n"
            "name: rsi-state\n"
            f"description: Current run RSI progress, active sub-plugins, and regression guardrails for {role}\n"
            f"updated_at: {today}\n"
            "---\n\n"
            f"Lane `{role}` ({lane['name']}) initialized at B0 for the current from-scratch run.\n"
            "- **Why:** Keep each from-scratch run clean while feeding same-run Keep/Discard lessons through native User Memory.\n"
            f"- **How to apply:** Implement modular rules in `{lane['path']}` or `bot/lanes/{role}/*.py` and chain `python3 -B .local/self_check.py && git add ... && git commit`.\n"
        )
    else:
        items=[notes] if isinstance(notes,dict) else list(notes or ())
        stats=(outcome or {}).get("stats",{})
        by_skill=stats.get("by_skill",{})
        skill_summary=[]
        for sk in lane["skills"]:
            for prefix in ("single/","pair/"):
                k=prefix+sk
                if k in by_skill:
                    s_info=by_skill[k]
                    skill_summary.append(f"{k}={s_info.get('passed',0)}/{s_info.get('total',0)}")
        kept_notes=[n for n in items if isinstance(n,dict) and n.get("decision")=="accepted"]
        last_note=items[-1] if items else {}
        last_dec=last_note.get("decision","none")
        last_rnd=last_note.get("round","?")
        last_tried=str(last_note.get("tried",""))[:120]
        score_hook=", ".join(skill_summary) if skill_summary else "memory support"
        fail_diag=_lane_failure_breakdown(outcome,rows,role)
        index_text=(
            f"- [Autoresearch RSI State](rsi-state.md) — {lane['name']} kept {len(kept_notes)}/{len(items)} rounds "
            f"({score_hook}; {fail_diag}); last R{last_rnd}={last_dec}\n"
        )
        body_lines=[
            "---",
            "name: rsi-state",
            f"description: Current run RSI progress, failure mode diagnostics, and regression guardrails for {role}",
            f"updated_at: {today}",
            "---",
            "",
            f"# {lane['name']} (`{role}`) — RSI memory for this experiment",
            f"- Current skill scores: `{score_hook}` | Accepted rounds: `{len(kept_notes)}/{len(items)}`",
            f"- Failure modes (`failure_modes`): `{fail_diag}` (`abstain`=missed coverage/refusal, `fact_error`=wrong calculation or context, `detail_missing`=missing required information, `action_mismatch`=answer/clarification mismatch)",
            f"- Latest round (R{last_rnd}) decision: `{last_dec}` — {last_tried}",
            "- **Why:** Preserve passing rules, prevent cross-domain template leakage (always respect `label.incompatible` and context boundaries), and avoid repeating rejected patterns or uncommitted timeouts.",
            f"- **How to apply:** Read `.local/PLAN.md` and `.local/lane-notes/{role}.md`; keep existing passing branches intact and chain `self_check.py && git commit`.",
        ]
        reflections=[n.get("agent_reflection") for n in items if isinstance(n,dict) and n.get("agent_reflection")]
        if reflections:
            body_lines.append(f"- **Lane reflection (`agent_reflection`):** {reflections[-1]}")
        if last_note.get("uncommitted_draft_file"):
            df=last_note["uncommitted_draft_file"]
            body_lines.append(f"- **Draft to recover:** `.local/drafts/{df}` remains uncommitted from the previous round; reuse, repair and commit it promptly.")
        for c in last_note.get("cases",())[:2]:
            body_lines.append(f"- Repair/regression case `{c.get('id')}` ({c.get('kind')}): `reason={c.get('reason')}` | `module={c.get('module')}`")
        body_text="\n".join(body_lines)+"\n"
    for d in target_dirs:
        try:
            d.mkdir(parents=True,exist_ok=True)
            (d/"rsi-state.md").write_text(body_text,encoding="utf-8")
            (d/"MEMORY.md").write_text(index_text,encoding="utf-8")
        except OSError:
            pass


_SKILL_SECTION4_HEADER = "## 4. In-Run Evolved Patterns & Guardrails (Auto-Evolved)"


def _evolve_skill_text(seed_text, role, role_history, records, outcome, rows, *, reset=False):
    if reset or role not in LANES:
        return seed_text
    lane=LANES[role]
    if isinstance(role_history,dict):
        notes=list(role_history.get(role) or ())
    elif isinstance(role_history,(list,tuple)):
        notes=list(role_history)
    else:
        notes=[]
    recs=list(records or ())
    for r in recs:
        if isinstance(r,dict) and r.get("role")==role and isinstance(r.get("role_note"),dict):
            rn=r["role_note"]
            if not any(isinstance(n,dict) and n.get("round")==rn.get("round") for n in notes):
                notes.append(rn)
    stats=(outcome or {}).get("stats",{}) if isinstance(outcome,dict) else {}
    by_skill=stats.get("by_skill",{})
    skill_summary=[]
    for sk in lane["skills"]:
        for prefix in ("single/","pair/"):
            k=prefix+sk
            if k in by_skill:
                s_info=by_skill[k]
                skill_summary.append(f"{k}={s_info.get('passed',0)}/{s_info.get('total',0)}")
    score_hook=", ".join(skill_summary) if skill_summary else "shared_memory_support"
    fail_diag=_lane_failure_breakdown(outcome,rows,role) or "pending"
    own_accepted=[]
    cross_accepted=[]
    for n in notes:
        if isinstance(n,dict) and n.get("decision")=="accepted":
            rnd=n.get("round","?")
            tried=str(n.get("tried","")).strip() or "accepted candidate"
            t_ids=", ".join(str(x) for x in (n.get("target_ids") or ())[:4])
            target_part=f" (targets: `{t_ids}`)" if t_ids else ""
            own_accepted.append(f"  - **Round {rnd} (`{role}`, accepted)**{target_part}: {tried}")
    for r in recs:
        if not isinstance(r,dict) or r.get("decision")!="accepted" or r.get("role")==role:
            continue
        r_idx=r.get("index","?")
        r_role=r.get("role","?")
        rn=r.get("role_note") or {}
        tried=str(rn.get("tried") or "accepted candidate").strip()
        cross_accepted.append(f"  - **Round {r_idx} (`{r_role}`, cross-lane accepted)**: {tried}")
    accepted_lines=own_accepted[-6:]+cross_accepted[-3:]
    own_guards=[]
    cross_guards=[]
    for n in notes:
        if not isinstance(n,dict):
            continue
        rnd=n.get("round","?")
        dec=n.get("decision","")
        if dec in {"regression","no_improvement"}:
            tried=str(n.get("tried","")).strip()
            cases_desc=[]
            for c in (n.get("cases") or ())[:3]:
                if isinstance(c,dict):
                    cases_desc.append(f"`{c.get('id')}` ({c.get('kind')}: reason=`{c.get('reason')}`, module=`{c.get('module')}`)")
            c_str="; ".join(cases_desc) if cases_desc else f"tried={tried[:100]}"
            own_guards.append(f"  - **Round {rnd} (`{role}`, `{dec}`)**: {c_str}")
        for ic in (n.get("intercepted") or ())[:3]:
            if isinstance(ic,dict):
                own_guards.append(
                    f"  - **Round {rnd} Interception Guard**: `{ic.get('id')}` originally passed via `{ic.get('from')}`, intercepted by `{ic.get('by')}` (reason=`{ic.get('reason')}`)"
                )
    for r in recs:
        if not isinstance(r,dict):
            continue
        r_idx=r.get("index","?")
        r_role=r.get("role","?")
        if r_role!=role and r.get("decision") in {"regression","no_improvement"} and r.get("regressed"):
            regs=", ".join(str(x) for x in (r.get("regressed") or ())[:3])
            cross_guards.append(f"  - **Round {r_idx} (`{r_role}`, `{r.get('decision')}`)**: regressed on `{regs}`")
        for ic in (r.get("intercepted") or ())[:3]:
            if isinstance(ic,dict) and r_role!=role:
                cross_guards.append(
                    f"  - **Round {r_idx} Cross-Lane Interception (`{r_role}`)**: `{ic.get('id')}` from `{ic.get('from')}` intercepted by `{ic.get('by')}` (reason=`{ic.get('reason')}`)"
                )
    guard_lines=own_guards[-6:]+cross_guards[-3:]
    sec4_lines=[
        _SKILL_SECTION4_HEADER,
        f"- **Active Lane Snapshot (`{role}` / {lane['name']})**: target=`{lane['path']}` | sub-skills=`{score_hook}` | unsolved_failure_modes=`{fail_diag}`",
        "- **Verified Accepted Rule Abstractions (`decision == \"accepted\"`)**:",
    ]
    if accepted_lines:
        sec4_lines.extend(accepted_lines)
    else:
        sec4_lines.append("  - *(No accepted rule commits recorded yet in the current run — prioritize a minimal, high-precision rule that passes `self_check.py`.)*")
    sec4_lines.append("- **Regression & Cross-Lane Interception Guardrails (`regression` / `no_improvement` / `intercepted`)**:")
    if guard_lines:
        sec4_lines.extend(guard_lines)
    else:
        sec4_lines.append("  - *(Zero regressions or cross-lane interceptions recorded so far — maintain strict `len(history)` and intent guards.)*")
    sec4_text="\n".join(sec4_lines)+"\n"
    if _SKILL_SECTION4_HEADER in seed_text:
        prefix=seed_text.split(_SKILL_SECTION4_HEADER,1)[0]
        return prefix+sec4_text
    return seed_text.rstrip()+"\n\n"+sec4_text


def sync_agent_skill(token_file, project, run, role, role_history, records, outcome, rows, *, reset=False):
    if role not in LANES:
        return ""
    seed_path=ROOT/"penguin/skills/dialogue-autoresearch-rsi/SKILL.md"
    seed_text=seed_path.read_text(encoding="utf-8") if seed_path.is_file() else f"# Dialogue Autoresearch & RSI Meta-Skill\n\n{_SKILL_SECTION4_HEADER}\n"
    skill_text=_evolve_skill_text(seed_text,role,role_history,records,outcome,rows,reset=reset)
    target_files=[]
    if run is not None:
        target_files.append(Path(run)/"agent-skills"/role/"SKILL.md")
    if token_file is not None and project:
        harness_skill=(
            Path(token_file).resolve().parent
            /"projects"/project/"agents"/role/"agent_state"/"skills"/"dialogue-autoresearch-rsi"/"SKILL.md"
        )
        target_files.append(harness_skill)
    for fpath in target_files:
        try:
            fpath.parent.mkdir(parents=True,exist_ok=True)
            fpath.write_text(skill_text,encoding="utf-8")
        except OSError:
            pass
    return skill_text


@dataclass(frozen=True)
class Job:
    index: int
    role: str
    workspace: Path
    parent: str
    message: str
    target_ids: tuple = ()


def _attach_memory_preview(workspace, targets):
    ws_bot=Path(workspace)/"bot"
    ds_dir=ws_bot/"lanes"/"dialogue_state"
    has_ds=ds_dir.is_dir() and any(not p.name.startswith("_") for p in ds_dir.glob("*.py"))
    if not targets or (not (ws_bot/"memory.py").is_file() and not has_ds):
        return targets
    dialogues=[list(item.get("history",()))+[item.get("prompt","")] for item in targets]
    probe_code=(
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import bot as bot_mod\n"
        "_obs_fn = getattr(bot_mod, 'observe_memory', None)\n"
        "out = []\n"
        "for turns in json.loads(sys.stdin.read()):\n"
        "    try:\n"
        "        if callable(_obs_fn):\n"
        "            obs, _ = _obs_fn(tuple(turns))\n"
        "        else:\n"
        "            from memory import observe\n"
        "            obs = observe(tuple(turns))\n"
        "    except Exception:\n"
        "        obs = None\n"
        "    if isinstance(obs, dict) and (obs.get('topic') or obs.get('facts')):\n"
        "        topic = obs.get('topic')\n"
        "        facts = obs.get('facts')\n"
        "        if isinstance(facts, dict):\n"
        "            facts = {str(k)[:40]: (v if isinstance(v, (int, float, bool)) else str(v)[:120])\n"
        "                     for k, v in list(facts.items())[:12]}\n"
        "        elif facts is not None:\n"
        "            facts = str(facts)[:240]\n"
        "        out.append({'topic': str(topic)[:80] if topic is not None else None, 'facts': facts})\n"
        "    else:\n"
        "        out.append(None)\n"
        "print(json.dumps(out, ensure_ascii=False, default=str))\n"
    )
    try:
        proc=subprocess.run([sys.executable,"-B","-c",probe_code,str(ws_bot)],
                            input=json.dumps(dialogues,ensure_ascii=False),
                            capture_output=True,text=True,timeout=5)
        if proc.returncode!=0:
            return targets
        previews=json.loads(proc.stdout)
    except (subprocess.TimeoutExpired,OSError,json.JSONDecodeError,UnicodeError):
        return targets
    if not isinstance(previews,list) or len(previews)!=len(targets):
        return targets
    for item,preview in zip(targets,previews,strict=True):
        if isinstance(preview,dict) and (preview.get("topic") or preview.get("facts")):
            item["memory_observed"]=preview
    return targets


def prepare_task(index, role, control, run, development, rows, bootstrap, previous,
                 checkpoints=(), role_note=None, *, self_check=True, role_history=None,
                 records=(), b0_outcome=None, b0_commit=""):
    parent=development.bundle["commit"]
    workspace=run/f"task-{index:02}"
    if workspace.exists():
        import shutil
        shutil.rmtree(workspace)
    clone_local(control,workspace,parent)
    git(workspace,"sparse-checkout","set","--no-cone","/AGENTS.md","/.gitignore","/bot/")
    if bootstrap:
        example_id,_=BOOTSTRAP_FOCUS[index-1]
        targets=[{"id":example_id}] if any(r["id"]==example_id for r in rows) else []
        live_targets=[]
        guards=choose_guards(development.outcome,rows,role) if self_check else []
        message=bootstrap_order(parent,index,rows,self_check=self_check)
    else:
        targets=choose_cases(development.outcome,rows,index,role,role_note=role_note,paired_capability=True)
        ds_dir=workspace/"bot/lanes/dialogue_state"
        has_memory=(workspace/"bot/memory.py").is_file() or (
            ds_dir.is_dir() and any(not p.name.startswith("_") for p in ds_dir.glob("*.py"))
        )
        if has_memory and role!="dialogue_state":
            targets=_attach_memory_preview(workspace,targets)
        live_targets=choose_live_targets(development.outcome,checkpoints,role)
        guards=choose_guards(development.outcome,rows,role) if self_check else []
        message=work_order(parent,role,previous,targets,guards=guards,role_note=role_note,
                           self_check=self_check,has_memory=has_memory,live_targets=live_targets)
    if self_check:
        write_self_check(workspace,role,targets,guards,development.outcome,rows,checkpoints,live_targets=live_targets)
        write_plan_md(run,workspace,development.outcome,rows,role_history or {},current_role=role,self_check=self_check)
        if b0_outcome is not None or records:
            write_results_tsv(run,workspace,records,b0_outcome or development.outcome,b0_commit=b0_commit)
        if not bootstrap and role_note:
            write_lane_board(run,workspace,role,role_note,self_check=self_check)
        has_prior=bool((role_history or {}).get(role) or records)
        skill_text=sync_agent_skill(None,None,run,role,role_history or {},records,development.outcome,rows,reset=not has_prior)
        if skill_text:
            ws_skill=Path(workspace)/".local"/"SKILL.md"
            ws_skill.parent.mkdir(parents=True,exist_ok=True)
            ws_skill.write_text(skill_text,encoding="utf-8")
    return Job(index,role,workspace,parent,message,tuple(item["id"] for item in targets))


def integrate(job, task, control, run, history, development, rows, checkpoints, bootstrap, *, self_check=True):
    if task is None:
        return None,None
    index,role,workspace=job.index,job.role,job.workspace
    parent=development.bundle["commit"]
    before=development.outcome
    allowed=CAPABILITY_PATHS[role]
    record={"index":index,"role":role,"parent":parent,"assigned_parent":job.parent,"task":task}
    output=None
    commit_message=None
    if salvage_candidate(workspace,job.parent,role,allowed,self_check=self_check):
        record["salvaged"]=True
    try:
        candidate=inspect(workspace,job.parent,allowed)
        record["submitted_candidate"]=candidate["commit"]
        commit_message=git(workspace,"show","-s","--format=%B",candidate["commit"])
        if parent!=job.parent:
            staged=run/f"integrate-{index:02}"
            clone_local(control,staged,parent)
            git(staged,"fetch","--no-tags",str(workspace),candidate["commit"])
            git(staged,"cherry-pick","--no-gpg-sign",candidate["commit"])
            workspace=staged
            candidate=inspect(workspace,parent,allowed)
        paths=git_bytes(workspace,"diff","--name-only","--no-renames","-z",parent,candidate["commit"])
        record.update(candidate=candidate["commit"],source=candidate["source"],changed=candidate["changed"],
                      paths=paths.decode("utf-8").rstrip("\0").split("\0"))
        decision,regressed,output=development.decide(candidate,rows,checkpoints,role=role)
        if output is not None:
            save(run/f"answers-{index:02}.json",output)
            record.update(before_rank=rank(before),rank=rank(output))
            record.update(before_development_rank=development_rank(before),development_rank=development_rank(output))
            record["intercepted"]=interceptions(before,output)
        record.update(decision=decision,regressed=regressed)
    except (Rejected, subprocess.CalledProcessError, subprocess.TimeoutExpired, UnicodeError) as error:
        if task["result"]!="task_end":
            record["decision"]="stopped_before_candidate"
        else:
            record.update(decision="invalid", detail=str(error) if isinstance(error,Rejected) else type(error).__name__)
    record["role_note"]=summarize_role_note(record,commit_message,role,rows,output,workspace=job.workspace,
                                            target_ids=getattr(job,"target_ids",()))
    artifact=None
    if record["decision"]=="accepted":
        artifact=candidate
        git(control,"fetch","--no-tags",str(workspace),artifact["commit"])
        git(control,"merge","--ff-only",artifact["commit"])
    save(run/f"round-{index:02}.json",record)
    if artifact and bootstrap:
        save(run/"b1-lock.json",{"commit":artifact["commit"],"source":artifact["source"]},once=True)
    history.round(record,before,output,development.bundle,bootstrap)
    return record,artifact


def candidate_task(index, dispatch, control, run, history, development, rows, checkpoints, bootstrap, previous, budget,
                   *, self_check=True):
    job=prepare_task(index,BOOTSTRAP_ROLE,control,run,development,rows,bootstrap,previous,
                     checkpoints,self_check=self_check)
    return integrate(job,dispatch.run(job.role,job.workspace,job.message,budget),
                     control,run,history,development,rows,checkpoints,bootstrap,self_check=self_check)


def public_deck():
    manifest=read(ROOT/"benchmark/corpus-manifest.json")
    for name,wanted in manifest["files_sha256"].items():
        if digest(ROOT/"benchmark"/name)!=wanted:
            raise ValueError("a frozen method file changed")
    declared=manifest["decks"]["development"]
    rows=[]
    for file,expected in (("development.json","dataset_sha256"),("development-robustness.json","robustness_sha256")):
        path=ROOT/"benchmark"/file
        if digest(path)!=declared[expected]:
            raise ValueError("a frozen public development deck changed")
        rows.extend(read(path))
    path=ROOT/"benchmark/public-checkpoints.json"
    return rows,read(path),digest(path)


def record_progress(dispatch, history, development, completed_rounds, last_round, b1_formed):
    stats=development.outcome["stats"]
    dispatch.progress={
        "completed_rounds":completed_rounds,
        "last_round":None if last_round is None else last_round["index"],
        "last_decision":None if last_round is None else last_round["decision"],
        "last_task_result":None if last_round is None else last_round["task"]["result"],
        "b1_formed":b1_formed,
        "retained_source_commit":development.bundle["commit"],
        "published_commit":git(history.directory,"rev-parse","HEAD"),
        "public_objective_first_turn":stats["single"].get("objective",{"passed":0,"total":0}),
        "public_strict_pairs":stats["multi"].get("strict_pair",{"passed":0,"total":0}),
    }
    dispatch.flush("between_tasks")


def observation(ledger):
    pending=ledger["pending"]
    return {"state":ledger["state"],"stop_reason":ledger.get("stop_reason"),
            "settled_requests":ledger["used"],"request_cap":ledger["cap"],
            "settled_requests_complete":all(task.get("request_count_complete",True) for task in ledger["tasks"]),
            "pending_reservation":pending["reserved"] if pending else 0,
            "published_progress":ledger.get("progress")}


def observe(args):
    snapshot={"run_id":args.run_dir.name,"observed_at":datetime.now(timezone.utc).isoformat()}
    try:
        config=read(args.run_dir/"run-config.json")
        snapshot["started_at"]=config.get("started_at")
        snapshot.update(observation(read(args.run_dir/"dispatch.json")))
    except FileNotFoundError:
        snapshot["state"]="initializing" if args.run_dir.is_dir() else "not_started"
    print(json.dumps(snapshot,ensure_ascii=False))
    return 0


def optimize(args):
    if not args.start_real:
        raise SystemExit("Formal optimization requires --start-real")
    run=args.run_dir
    resume=getattr(args,"resume",False) and run.is_dir() and (run/"b0.json").is_file()
    if not resume:
        run.mkdir(mode=0o700,parents=True,exist_ok=False)
    with lock(run):
        if resume and (run/"handoff.json").is_file():
            envelope=read(run/"handoff.json")
            disp=read(run/"dispatch.json") if (run/"dispatch.json").is_file() else {}
            print(json.dumps({"handoff_sha256":envelope["sha256"],"candidates":len(envelope["handoff"]["candidates"]),
                              "model_requests":disp.get("used",0),"stop_reason":disp.get("stop_reason","resumed_frozen"),
                              "resumed":True},ensure_ascii=False))
            return 0
        rows,checkpoints,checkpoint_sha=public_deck()
        starting_commit=git(args.source,"rev-parse","HEAD")
        self_check=getattr(args,"self_check",True)
        passes=getattr(args,"passes",2)
        control=run/"controller-git"
        all_records=[]
        role_history={}
        snapshots=[]
        b1=None
        if resume:
            b0=read(run/"b0-artifact.json")
            baseline=read(run/"b0.json")
            history=PublicHistory(run/"public-git",run.name,args.source,starting_commit,control,resume=True)
            developer=Development(b0,baseline,{b0["source"]})
            dispatch=Dispatch(args.server,args.token_file,args.project,run/"dispatch.json",
                              args.task_stall_seconds,args.task_hard_seconds,args.requests)
            if (run/"b1-lock.json").is_file():
                b1_meta=read(run/"b1-lock.json")
                b1=export(control,b1_meta["commit"])
            round_files=sorted(run.glob("round-*.json"),key=lambda p:int(p.stem.split("-")[1]))
            for rf in round_files:
                rec=read(rf)
                all_records.append(rec)
                r_idx=rec["index"]
                if "role_note" in rec:
                    role_history.setdefault(rec["role"],[]).append(rec["role_note"])
                if rec.get("source"):
                    developer.seen.add(rec["source"])
                t_info=rec.get("task") or {}
                dispatch.used+=int(t_info.get("requests",0))
                if t_info:
                    dispatch.records.append(t_info)
                    if t_info.get("session"):
                        dispatch.routes.append(t_info["session"])
                if rec.get("decision")=="accepted" and rec.get("candidate"):
                    cand_bundle=export(control,rec["candidate"])
                    ans_file=run/f"answers-{r_idx:02}.json"
                    cand_out=read(ans_file) if ans_file.is_file() else evaluate_bundle(cand_bundle,rows,checkpoints)
                    developer.bundle=cand_bundle
                    developer.outcome=cand_out
                    if b1 is not None and cand_bundle["source"]!=b1["source"]:
                        snapshots.append((cand_bundle,rank(cand_out)))
                    elif b1 is None:
                        b1=cand_bundle
            completed_rounds=len(all_records)
            last=all_records[-1] if all_records else {"rank":rank(baseline)}
            for r_id in LANES:
                if role_history.get(r_id):
                    sync_agent_memory(args.token_file,args.project,run,r_id,role_history[r_id],developer.outcome,rows)
                    sync_agent_skill(args.token_file,args.project,run,r_id,role_history,all_records,developer.outcome,rows)
                else:
                    sync_agent_memory(args.token_file,args.project,run,r_id,(),developer.outcome,rows,reset=True)
                    sync_agent_skill(args.token_file,args.project,run,r_id,role_history,all_records,developer.outcome,rows,reset=True)
            write_plan_md(run,None,developer.outcome,rows,role_history,self_check=self_check)
            write_results_tsv(run,None,all_records,baseline,b0_commit=b0["commit"])
            record_progress(dispatch,history,developer,completed_rounds,all_records[-1] if all_records else None,b1 is not None)
            dispatch.verify_masks(("/mnt","/run/WSL",*args.mask_root))
        else:
            save(run/"run-config.json",{"source":starting_commit,
                                      "started_at":datetime.now(timezone.utc).isoformat(),
                                      "task_stall_seconds":args.task_stall_seconds,"task_hard_seconds":args.task_hard_seconds,
                                      "requests":args.requests,"parallel":args.parallel,"passes":passes,
                                      "self_check":self_check,"lanes":list(LANES),"checkpoints":checkpoint_sha})
            b0=setup_baseline(args.source,control)
            baseline=evaluate_bundle(b0,rows,checkpoints)
            save(run/"b0.json",baseline)
            save(run/"b0-artifact.json",b0)
            history=PublicHistory(run/"public-git",run.name,args.source,starting_commit,control)
            history.baseline(b0,baseline)
            developer=Development(b0,baseline,{b0["source"]})
            dispatch=Dispatch(args.server,args.token_file,args.project,run/"dispatch.json",
                              args.task_stall_seconds,args.task_hard_seconds,args.requests)
            completed_rounds=0
            for r_id in LANES:
                sync_agent_memory(args.token_file,args.project,run,r_id,(),baseline,rows,reset=True)
                sync_agent_skill(args.token_file,args.project,run,r_id,role_history,all_records,baseline,rows,reset=True)
            write_plan_md(run,None,baseline,rows,role_history,self_check=self_check)
            write_results_tsv(run,None,all_records,baseline,b0_commit=b0["commit"])
            record_progress(dispatch,history,developer,completed_rounds,None,False)
            dispatch.verify_masks(("/mnt","/run/WSL",*args.mask_root))
            last={"rank":rank(baseline)}
        stop_reason="bootstrap_attempt_limit"
        start_boot=max((r["index"] for r in all_records if r["index"]<=MAX_BOOTSTRAP_TASKS),default=0)+1
        if not b1:
            for i in range(start_boot,MAX_BOOTSTRAP_TASKS+1):
                record,artifact=candidate_task(i,dispatch,control,run,history,developer,rows,checkpoints,True,last,
                                               MAX_BOOTSTRAP_REQUESTS-dispatch.used,self_check=self_check)
                if not record:
                    stop_reason="request_reservation_unavailable"
                    break
                completed_rounds+=1
                all_records.append(record)
                record_progress(dispatch,history,developer,completed_rounds,record,artifact is not None)
                last=record
                role_history.setdefault(record["role"],[]).append(record["role_note"])
                write_lane_board(run,None,record["role"],role_history[record["role"]],self_check=self_check)
                sync_agent_memory(args.token_file,args.project,run,record["role"],role_history[record["role"]],developer.outcome,rows)
                sync_agent_skill(args.token_file,args.project,run,record["role"],role_history,all_records,developer.outcome,rows)
                write_plan_md(run,None,developer.outcome,rows,role_history,self_check=self_check)
                write_results_tsv(run,None,all_records,baseline,b0_commit=b0["commit"])
                if artifact:
                    b1=artifact
                    break
        if not b1:
            dispatch.flush("b1_not_formed",stop_reason=stop_reason)
            print("No B1 crossed the public threshold within the bootstrap budget.")
            return 2
        stop_reason="lane_pass_limit"
        feedback=[last]
        max_done_index=max((r["index"] for r in all_records),default=MAX_BOOTSTRAP_TASKS)
        next_index=max(MAX_BOOTSTRAP_TASKS+1,max_done_index+1)
        lanes=list(LANES)
        completed_post_b1=sum(1 for r in all_records if r["index"]>MAX_BOOTSTRAP_TASKS)
        start_pass=min(passes,completed_post_b1//max(1,len(lanes))) if resume else 0
        for pass_index in range(start_pass,passes):
            accepted_at_start=len(snapshots)
            dev_rank_at_start=development_rank(developer.outcome)
            remaining_lanes=schedule_lanes(lanes,role_history,developer.outcome,rows,first_pass=(pass_index==0))
            isolate_mem=(len(rows)>=50)
            while remaining_lanes:
                available=(args.requests-dispatch.used)//MAX_TASK_REQUESTS
                size=min(args.parallel,available)
                if size==0:
                    stop_reason="request_reservation_unavailable"
                    break
                wave_roles=next_wave_lanes(remaining_lanes,size,isolate_memory=isolate_mem)
                jobs=[prepare_task(next_index+i,role,control,run,developer,rows,False,feedback,
                                   checkpoints,role_history.get(role),self_check=self_check,
                                   role_history=role_history,records=all_records,
                                   b0_outcome=baseline,b0_commit=b0["commit"])
                      for i,role in enumerate(wave_roles)]
                next_index+=len(jobs)
                del remaining_lanes[:len(wave_roles)]
                feedback=[]
                for job,task in zip(jobs,dispatch.wave(jobs),strict=True):
                    record,artifact=integrate(job,task,control,run,history,developer,rows,checkpoints,False,
                                              self_check=self_check)
                    completed_rounds+=1
                    all_records.append(record)
                    record_progress(dispatch,history,developer,completed_rounds,record,True)
                    feedback.append(record)
                    role_history.setdefault(job.role,[]).append(record["role_note"])
                    write_lane_board(run,None,job.role,role_history[job.role],self_check=self_check)
                    sync_agent_memory(args.token_file,args.project,run,job.role,role_history[job.role],developer.outcome,rows)
                    sync_agent_skill(args.token_file,args.project,run,job.role,role_history,all_records,developer.outcome,rows)
                    write_plan_md(run,None,developer.outcome,rows,role_history,self_check=self_check)
                    write_results_tsv(run,None,all_records,baseline,b0_commit=b0["commit"])
                    if artifact:
                        snapshots.append((artifact,rank(developer.outcome)))
            if remaining_lanes:
                break
            rank_improved_in_pass=development_rank(developer.outcome)!=dev_rank_at_start
            if len(snapshots)==accepted_at_start or not rank_improved_in_pass:
                stop_reason="no_acceptance_in_lane_pass"
                break
        cap=read(ROOT/"benchmark/split-policy.json")["validation_candidate_cap"]
        try:
            envelope=frozen_handoff(b0,b1,snapshots,dispatch.all_idle(),cap)
        except (Exception,SystemExit):
            dispatch.flush("halted_before_handoff",stop_reason="idle_unconfirmed")
            raise
        save(run/"handoff.json",envelope,once=True)
        dispatch.flush("frozen",stop_reason=stop_reason)
        print(json.dumps({"handoff_sha256":envelope["sha256"],"candidates":len(envelope["handoff"]["candidates"]),
                          "model_requests":dispatch.used,"stop_reason":stop_reason},ensure_ascii=False))
        return 0


def evaluate(args):
    if not args.start_real:
        raise SystemExit("Formal holdout evaluation requires --start-real")
    args.out.mkdir(mode=0o700,parents=True,exist_ok=True)
    with lock(args.out):
        policy=read(ROOT/"benchmark/split-policy.json")
        expected=read(ROOT/"benchmark/corpus-manifest.json")["decks"]
        public_deck()
        summary=independent_evaluation(read(args.handoff),args.expected_sha256,expected,args.sealed,args.out,policy,
                                       supplied_robustness=True)
        print(json.dumps(summary,ensure_ascii=False))
    return 0


def recover(args):
    # A crashed run does not get an automatic retry. Abort its known sessions to leave a clean endpoint.
    path=args.run_dir/"dispatch.json"
    with lock(args.run_dir):
        status=read(path)
        proxy=Dispatch.__new__(Dispatch)
        from penguin_tasks import Client
        proxy.api=Client(args.server,args.token_file)
        routes=proxy.recover_routes(status)
        for ledger in (args.run_dir/"wave-ledgers").glob("*.json"):
            routes.update(proxy.recover_routes(read(ledger)))
        for route in sorted(routes):
            if proxy.state(route)["status"]!="idle":
                proxy.abort(route)
        save(args.run_dir/"recovered-idle.json",{"verified_idle":True,"sessions":sorted(routes)},once=True)
    return 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="mode",required=True)
    opt=subs.add_parser("optimize")
    judge=subs.add_parser("evaluate")
    cleanup=subs.add_parser("recover")
    viewer=subs.add_parser("observe")
    viewer.add_argument("--run-dir",required=True,type=Path)
    for cli in (opt,cleanup):
        cli.add_argument("--run-dir",required=True,type=Path)
        cli.add_argument("--server",required=True)
        cli.add_argument("--token-file",required=True,type=Path)
    opt.add_argument("--source",required=True,type=Path)
    opt.add_argument("--project",default="chatbot_rsi_scratch_dev")
    opt.add_argument("--task-stall-seconds",type=int,default=DEFAULT_TASK_STALL_SECONDS)
    opt.add_argument("--task-hard-seconds",type=int,default=DEFAULT_TASK_HARD_SECONDS)
    opt.add_argument("--requests",type=int,default=DEFAULT_REQUESTS)
    opt.add_argument("--parallel",type=int,default=DEFAULT_PARALLEL)
    opt.add_argument("--passes",type=int,default=MAX_LANE_PASSES)
    opt.add_argument("--no-self-check",dest="self_check",action="store_false",
                     help="Disable workspace-local public self-check before candidate commits.")
    opt.add_argument("--resume",action="store_true",
                     help="Idempotently resume an interrupted optimization run from its latest persisted round.")
    opt.add_argument("--mask-root",required=True,action="append",help="One evaluator-owned tree to confirm is masked.")
    for cli in (opt,judge):
        cli.add_argument("--start-real",action="store_true")
    for name in ("sealed","out","handoff"):
        judge.add_argument("--"+name,required=True,type=Path)
    judge.add_argument("--expected-sha256",required=True)
    args=parser.parse_args()
    if args.mode=="optimize" and not (0<args.task_stall_seconds<=args.task_hard_seconds and args.requests>0 and args.passes>=1):
        parser.error("require positive request, pass, and task limits, with the stall limit no greater than the hard limit")
    if args.mode=="optimize" and not 1<=args.parallel<=len(LANES):
        parser.error("parallel must fit the development roster")
    return {"optimize":optimize,"evaluate":evaluate,"recover":recover,"observe":observe}[args.mode](args)


if __name__=="__main__":
    raise SystemExit(main())
