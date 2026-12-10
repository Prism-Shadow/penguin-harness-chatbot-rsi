"""Workspace-local public self-check run before an Agent commits a candidate."""
import ast
from importlib import import_module
from importlib.util import find_spec
import json
from pathlib import Path
import sys
from types import MappingProxyType

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
if (ROOT / "benchmark").is_dir():
    sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "bot"))

if find_spec("bot") is not None:
    import bot as bot_mod
    from bot import Bot, _unpack
else:
    bot_mod = None
    Bot = None
    _unpack = None
from rule_score import ABSTAIN_RE, diagnose_human_quality, grade, norm, positive_hit, read

_OBSERVE_MEMORY = getattr(bot_mod, "observe_memory", None)


def _is_memory_active(obs):
    if not isinstance(obs, dict):
        return False
    if bool(obs.get("topic")):
        return True
    facts = obs.get("facts")
    if isinstance(facts, dict) and any(bool(v) for v in facts.values()):
        return True
    return any(k not in {"turns", "topic", "facts"} and bool(v) for k, v in obs.items())


def _collect_memory(turns):
    if callable(_OBSERVE_MEMORY):
        return _OBSERVE_MEMORY(turns)
    memory = {"turns": turns, "topic": None, "facts": {}}
    last_error = None
    if find_spec("memory") is not None:
        try:
            observed = import_module("memory").observe(turns)
        except Exception as exc:
            last_error = f"memory: {type(exc).__name__}: {exc}"
            observed = None
        if isinstance(observed, dict):
            memory.update(observed)
    memory["turns"] = turns
    return memory, last_error


def _probe_module_error(role, history):
    if not role:
        return None
    lane_dir = ROOT / "bot" / "lanes" / role
    has_sub = lane_dir.is_dir() and any(not p.name.startswith("_") for p in lane_dir.glob("*.py"))
    if role == "dialogue_state":
        if find_spec("memory") is None and not has_sub:
            return None
    elif find_spec(role) is None and not has_sub:
        return None
    turns = tuple(history)
    memory, mem_err = _collect_memory(turns)
    if role == "dialogue_state" and mem_err is not None:
        return mem_err
    view = MappingProxyType(memory)
    if lane_dir.is_dir():
        for sub_path in sorted(lane_dir.glob("*.py")):
            if sub_path.name.startswith("_"):
                continue
            try:
                sub_mod = import_module(f"lanes.{role}.{sub_path.stem}")
                fn = getattr(sub_mod, "answer", None)
                if callable(fn):
                    _unpack(fn(turns, view))
            except Exception as exc:
                return f"{type(exc).__name__}: {exc}"
    if role != "dialogue_state" and find_spec(role) is not None:
        try:
            _unpack(import_module(role).answer(turns, view))
        except Exception as exc:
            return f"{type(exc).__name__}: {exc}"
    return None


def _uncalled_in_file(mod_path):
    if not mod_path.is_file():
        return []
    try:
        tree = ast.parse(mod_path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return []
    has_entry = any(
        isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name in {"answer", "observe", "analyze"}
        for stmt in tree.body
    )
    if not has_entry:
        return []
    defined = []
    referenced = set()
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if stmt.name not in {"answer", "observe", "analyze"}:
                defined.append(stmt.name)
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Name) and sub.id != stmt.name:
                    referenced.add(sub.id)
        else:
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Name):
                    referenced.add(sub.id)
    return [name for name in defined if name not in referenced]


def _find_uncalled_helpers(role):
    if not role:
        return []
    filename = "memory.py" if role == "dialogue_state" else f"{role}.py"
    uncalled = list(_uncalled_in_file(ROOT / "bot" / filename))
    lane_dir = ROOT / "bot" / "lanes" / role
    if lane_dir.is_dir():
        for sub_path in sorted(lane_dir.glob("*.py")):
            if not sub_path.name.startswith("_"):
                for name in _uncalled_in_file(sub_path):
                    if name not in uncalled:
                        uncalled.append(name)
    return uncalled


def run_dialogue(history):
    bot = Bot()
    reply = bot.reply(list(history))
    module = getattr(bot, "last_module", "bot")
    last_error = getattr(bot, "last_error", None)
    if not isinstance(reply, str) or len(reply) > 1500:
        return reply, module, False, "empty_or_excessive", last_error
    return reply, module, True, None, last_error


def _diagnose_cross_domain_leakage(dialogue, reply, label=None, prev_reply=None, *, passed=None, reason=None):
    if not isinstance(reply, str) or not reply.strip():
        return []
    last = dialogue[-1] if dialogue and isinstance(dialogue[-1], str) else ""
    if passed is None and isinstance(label, dict) and "action" in label:
        passed, reason = grade({"prompt": last, "skill": "", "label": label}, reply)
    tags = []
    if passed is False and reason == "should_answer_directly" and ("？" in reply or "?" in reply):
        tags.append("unexpected_question_on_statement")
    prior = prev_reply if prev_reply is not None else (
        dialogue[-2]
        if isinstance(dialogue, (list, tuple)) and len(dialogue) >= 3 and len(dialogue) % 2 == 1 and isinstance(dialogue[-2], str)
        else None
    )
    if (isinstance(prior, str)
            and norm(prior)
            and norm(reply)
            and not ABSTAIN_RE.search(norm(reply))
            and norm(reply) == norm(prior)):
        tags.append("consecutive_repeat_detected")
    return tags


def main():
    spec = read(HERE / "cases.json")
    role = spec.get("role")
    memory_ok = True
    memory_active = False
    memory_error = None
    ds_dir = ROOT / "bot" / "lanes" / "dialogue_state"
    has_ds_sub = ds_dir.is_dir() and any(not p.name.startswith("_") for p in ds_dir.glob("*.py"))
    if role == "dialogue_state" or find_spec("memory") is not None or has_ds_sub:
        if find_spec("memory") is None and not has_ds_sub:
            memory_ok = False
        else:
            for case in (*spec.get("targets", ()), *spec.get("guards", ())):
                observed, mem_err = _collect_memory(tuple(case["history"] + [case["prompt"]]))
                if mem_err is not None:
                    memory_ok = False
                    memory_error = mem_err
                    break
                if not isinstance(observed, dict):
                    memory_ok = False
                    break
                if _is_memory_active(observed):
                    memory_active = True
    regressed, intercepted, targets = [], [], []
    human_diagnostics = []
    guard_errors = []
    for case in spec.get("guards", ()):
        reply, module, valid, err, last_err = run_dialogue(case["history"] + [case["prompt"]])
        if last_err:
            guard_errors.append({"id": case["id"], "module_error": last_err})
        passed, reason = grade(case, reply) if valid else (False, err)
        if not passed:
            item = {"id": case["id"], "reason": reason, "module": module,
                    "before_module": case.get("module"), "reply": str(reply)[:160]}
            if last_err:
                item["module_error"] = last_err
            regressed.append(item)
            if module not in {None, "fallback", "bot", case.get("module")}:
                intercepted.append(item)
    passed_checks = set(spec.get("passed_checks", ()))
    for item in spec.get("checkpoints", ()):
        bot, history, replies = Bot(), [], []
        for user in item["users"]:
            history.append(user)
            reply = bot.reply(history.copy())
            replies.append(reply)
            history.append(reply)
        for check in item["checks"]:
            if not check.get("label"):
                continue
            turn = check["turn"]
            key = f'{item["id"]}:{turn}'
            if key not in passed_checks:
                continue
            reply = replies[turn - 1]
            prev_reply = replies[turn - 2] if turn >= 2 else None
            if not isinstance(reply, str) or len(reply) > 1500:
                passed, reason = False, "empty_or_excessive"
            elif (isinstance(prev_reply, str) and norm(reply) and not ABSTAIN_RE.search(norm(reply))
                  and norm(reply) == norm(prev_reply)):
                passed, reason = False, "consecutive_repeat_detected"
            else:
                probe = {"prompt": item["users"][turn - 1], "skill": item["skill"], "label": check["label"]}
                passed, reason = grade(probe, reply)
            if not passed:
                reg_entry = {"id": key, "reason": reason, "reply": str(reply)[:160]}
                if isinstance(reply, str):
                    label = check.get("label") or {}
                    reg_entry["missing_must"] = [
                        group for group in label.get("must", ())
                        if not any(tok in reply or positive_hit(norm(reply), tok) for tok in group)
                    ]
                    reg_entry["hit_incompatible"] = [
                        tok for tok in label.get("incompatible", ())
                        if tok in reply or positive_hit(norm(reply), tok)
                    ]
                regressed.append(reg_entry)
    has_target_error = False
    raw_pairs = {}
    for case in spec.get("targets", ()):
        dialogue = case["history"] + [case["prompt"]]
        reply, module, valid, err, last_err = run_dialogue(dialogue)
        passed, reason = grade(case, reply) if valid else (False, err)
        entry = {"id": case["id"], "pass": passed, "reason": reason,
                 "module": module, "reply": str(reply)[:160]}
        if case.get("pair_id"):
            entry["pair_id"] = case["pair_id"]
            raw_pairs.setdefault(case["pair_id"], []).append(entry)
        diag = diagnose_human_quality(case, reply) if isinstance(reply, str) else []
        for extra_tag in _diagnose_cross_domain_leakage(
            dialogue, reply, label=case.get("label"), passed=passed, reason=reason
        ):
            if extra_tag not in diag:
                diag.append(extra_tag)
        if diag:
            entry["diagnostics"] = diag
            for tag in diag:
                if tag not in human_diagnostics:
                    human_diagnostics.append(tag)
        if not passed and isinstance(reply, str):
            label = case.get("label") or {}
            entry["missing_must"] = [
                group for group in label.get("must", ())
                if not any(tok in reply or positive_hit(norm(reply), tok) for tok in group)
            ]
            entry["hit_incompatible"] = [
                tok for tok in label.get("incompatible", ())
                if tok in reply or positive_hit(norm(reply), tok)
            ]
        mod_err = _probe_module_error(role, dialogue) or last_err
        if mod_err is not None:
            entry["module_error"] = mod_err
            has_target_error = True
        targets.append(entry)
    pair_groups = {pid: grp for pid, grp in raw_pairs.items() if len(grp) >= 2}
    pairs_total = len(pair_groups)
    pairs_passed = sum(1 for grp in pair_groups.values() if all(t["pass"] for t in grp))
    live_results = []
    live_checks_passed = 0
    live_checks_total = 0
    for item in spec.get("live_targets", ()):
        bot, history, replies = Bot(), [], []
        for user in item.get("users", ()):
            history.append(user)
            reply = bot.reply(history.copy())
            replies.append(reply)
            history.append(reply)
        for check in item.get("checks", ()):
            live_checks_total += 1
            turn = check["turn"]
            key = f'{item["id"]}:{turn}'
            reply = replies[turn - 1]
            prev_reply = replies[turn - 2] if turn >= 2 else None
            probe = {"prompt": item["users"][turn - 1], "skill": item["skill"], "label": check["label"]}
            if not isinstance(reply, str) or len(reply) > 1500:
                passed, reason = False, "empty_or_excessive"
            elif (isinstance(prev_reply, str) and norm(reply) and not ABSTAIN_RE.search(norm(reply))
                  and norm(reply) == norm(prev_reply)):
                passed, reason = False, "consecutive_repeat_detected"
            else:
                passed, reason = grade(probe, reply)
            if passed:
                live_checks_passed += 1
            entry = {"id": key, "pass": passed, "reason": reason, "reply": str(reply)[:160]}
            diag = diagnose_human_quality(probe, reply, prev_reply=prev_reply) if isinstance(reply, str) else []
            for extra_tag in _diagnose_cross_domain_leakage(
                item.get("users", ())[:turn], reply, label=check.get("label"),
                prev_reply=prev_reply, passed=passed, reason=reason,
            ):
                if extra_tag not in diag:
                    diag.append(extra_tag)
            if diag:
                entry["diagnostics"] = diag
                for tag in diag:
                    if tag not in human_diagnostics:
                        human_diagnostics.append(tag)
            if not passed and isinstance(reply, str):
                label = check.get("label") or {}
                entry["missing_must"] = [
                    group for group in label.get("must", ())
                    if not any(tok in reply or positive_hit(norm(reply), tok) for tok in group)
                ]
                entry["hit_incompatible"] = [
                    tok for tok in label.get("incompatible", ())
                    if tok in reply or positive_hit(norm(reply), tok)
                ]
            live_results.append(entry)
    guards_total = len(spec.get("guards", ())) + len(passed_checks)
    targets_passed = sum(1 for item in targets if item["pass"])
    uncalled_helpers = _find_uncalled_helpers(role) if targets_passed < len(targets) else []
    target_gate_reason = None
    if role == "dialogue_state":
        ok = memory_ok and not regressed and (memory_active or pairs_passed >= 1 or targets_passed >= 1)
    elif not targets and not live_results:
        ok = memory_ok and not regressed
    elif pairs_total > 0:
        ok = memory_ok and not regressed and pairs_passed >= 1
        if memory_ok and not regressed and pairs_passed < 1:
            target_gate_reason = (
                f"FAILED: At least one complete (a,b) pair must pass; pairs_passed={pairs_passed}/{pairs_total}. "
                "Use a general rule for both conditions; do not hardcode one question."
            )
    else:
        ok = memory_ok and not regressed and (targets_passed >= 1 or live_checks_passed >= 1)
        if memory_ok and not regressed and not (targets_passed >= 1 or live_checks_passed >= 1):
            target_gate_reason = (
                f"FAILED: Single-turn targets or live checkpoints have not passed; targets_passed={targets_passed}/{len(targets)}; live_checks_passed={live_checks_passed}/{live_checks_total}. "
                "Inspect missing_must / hit_incompatible / diagnostics and repair the general rule."
            )
    if ok:
        next_step = "PASSED: If not yet committed, run git add and git commit now to deliver the candidate. Do not exhaust the eight-request limit without committing."
    elif target_gate_reason:
        next_step = f"{target_gate_reason}; after repair, chain python3 -B .local/self_check.py && git add ... && git commit in one command."
    else:
        next_step = "FAILED: Repair the issues, then chain python3 -B .local/self_check.py && git add ... && git commit in one command."
    if human_diagnostics:
        next_step += f"; Naturalness and continuity diagnostics: {human_diagnostics}"
    if uncalled_helpers:
        next_step += f"; Helpers defined but not called from the entrypoint: {uncalled_helpers}; check that they are connected."
    if has_target_error or guard_errors or memory_error:
        next_step += "; Runtime exception detected: inspect module_error / memory_error and repair it."
    summary = {
        "ok": ok,
        "memory_ok": memory_ok,
        "memory_active": memory_active,
        "guards_passed": guards_total - len(regressed),
        "guards_total": guards_total,
        "targets_passed": targets_passed,
        "targets_total": len(targets),
        "pairs_passed": pairs_passed,
        "pairs_total": pairs_total,
        "regressed": regressed,
        "intercepted": intercepted,
        "targets": targets,
        "next_step": next_step,
    }
    if human_diagnostics:
        summary["human_diagnostics"] = human_diagnostics
    if uncalled_helpers:
        summary["uncalled_helpers"] = uncalled_helpers
    if live_results:
        summary["live_checks_passed"] = live_checks_passed
        summary["live_checks_total"] = live_checks_total
        summary["live_targets"] = live_results
    if guard_errors:
        summary["guard_errors"] = guard_errors[:4]
    if memory_error is not None:
        summary["memory_error"] = memory_error
    print(json.dumps(summary, ensure_ascii=False))
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
