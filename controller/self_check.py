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
sys.path.insert(0, str(ROOT / "bot"))

from bot import Bot, _unpack
from rule_score import grade, read


def _is_memory_active(obs):
    if not isinstance(obs, dict):
        return False
    if bool(obs.get("topic")):
        return True
    facts = obs.get("facts")
    if isinstance(facts, dict) and any(bool(v) for v in facts.values()):
        return True
    return any(k not in {"turns", "topic", "facts"} and bool(v) for k, v in obs.items())


def _probe_module_error(role, history):
    if not role or role == "dialogue_state":
        return None
    lane_dir = ROOT / "bot" / "lanes" / role
    has_sub = lane_dir.is_dir() and any(not p.name.startswith("_") for p in lane_dir.glob("*.py"))
    if find_spec(role) is None and not has_sub:
        return None
    turns = tuple(history)
    memory = {"turns": turns, "topic": None, "facts": {}}
    if find_spec("memory") is not None:
        try:
            observed = import_module("memory").observe(turns)
        except Exception:
            observed = None
        if isinstance(observed, dict):
            memory.update(observed)
    memory["turns"] = turns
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
    if find_spec(role) is not None:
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
        isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name in {"answer", "observe"}
        for stmt in tree.body
    )
    if not has_entry:
        return []
    defined = []
    referenced = set()
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if stmt.name not in {"answer", "observe"}:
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


def main():
    spec = read(HERE / "cases.json")
    role = spec.get("role")
    memory_ok = True
    memory_active = False
    memory_error = None
    if role == "dialogue_state" or find_spec("memory") is not None:
        if find_spec("memory") is None:
            memory_ok = False
        else:
            try:
                mem_mod = import_module("memory")
            except Exception as exc:
                mem_mod = None
                memory_ok = False
                memory_error = f"{type(exc).__name__}: {exc}"
            if mem_mod is not None:
                for case in (*spec.get("targets", ()), *spec.get("guards", ())):
                    try:
                        observed = mem_mod.observe(tuple(case["history"] + [case["prompt"]]))
                    except Exception as exc:
                        memory_ok = False
                        memory_error = f"{type(exc).__name__}: {exc}"
                        break
                    if not isinstance(observed, dict):
                        memory_ok = False
                        break
                    if _is_memory_active(observed):
                        memory_active = True
    regressed, intercepted, targets = [], [], []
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
            key = f'{item["id"]}:{check["turn"]}'
            if key not in passed_checks:
                continue
            reply = replies[check["turn"] - 1]
            if not isinstance(reply, str) or len(reply) > 1500:
                passed, reason = False, "empty_or_excessive"
            else:
                probe = {"prompt": item["users"][check["turn"] - 1], "skill": item["skill"], "label": check["label"]}
                passed, reason = grade(probe, reply)
            if not passed:
                regressed.append({"id": key, "reason": reason, "reply": str(reply)[:160]})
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
        if not passed and isinstance(reply, str):
            label = case.get("label") or {}
            entry["missing_must"] = [group for group in label.get("must", ()) if not any(tok in reply for tok in group)]
            entry["hit_incompatible"] = [tok for tok in label.get("incompatible", ()) if tok in reply]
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
            key = f'{item["id"]}:{check["turn"]}'
            reply = replies[check["turn"] - 1]
            if not isinstance(reply, str) or len(reply) > 1500:
                passed, reason = False, "empty_or_excessive"
            else:
                probe = {"prompt": item["users"][check["turn"] - 1], "skill": item["skill"], "label": check["label"]}
                passed, reason = grade(probe, reply)
            if passed:
                live_checks_passed += 1
            entry = {"id": key, "pass": passed, "reason": reason, "reply": str(reply)[:160]}
            if not passed and isinstance(reply, str):
                label = check.get("label") or {}
                entry["missing_must"] = [group for group in label.get("must", ()) if not any(tok in reply for tok in group)]
                entry["hit_incompatible"] = [tok for tok in label.get("incompatible", ()) if tok in reply]
            live_results.append(entry)
    guards_total = len(spec.get("guards", ())) + len(passed_checks)
    targets_passed = sum(1 for item in targets if item["pass"])
    uncalled_helpers = _find_uncalled_helpers(role) if targets_passed < len(targets) else []
    target_gate_reason = None
    if role == "dialogue_state":
        ok = memory_ok and memory_active and not regressed
    elif not targets and not live_results:
        ok = memory_ok and not regressed
    elif pairs_total > 0:
        ok = memory_ok and not regressed and pairs_passed >= 1
        if memory_ok and not regressed and pairs_passed < 1:
            target_gate_reason = (
                f"FAILED: 多轮配对题需至少完整通过 1 对 (a,b) 正反配对（当前 pairs_passed={pairs_passed}/{pairs_total}），"
                "请用通用规则同时覆盖正反条件，切勿针对单题硬编码"
            )
    elif len(targets) >= 3:
        ok = memory_ok and not regressed and (targets_passed >= 2 or live_checks_passed >= 2)
        if memory_ok and not regressed and not (targets_passed >= 2 or live_checks_passed >= 2):
            target_gate_reason = (
                f"FAILED: 单轮同能力多场景工单需至少跨 2 个场景通过目标题或连续对话检查点（当前 targets_passed={targets_passed}/{len(targets)}，live_checks_passed={live_checks_passed}/{live_checks_total}），"
                "请提炼跨场景通用规则，切勿针对单题硬编码"
            )
    else:
        ok = memory_ok and not regressed and (targets_passed >= 1 or live_checks_passed >= 1)
    if ok:
        next_step = "PASSED: 若本轮尚未提交，请立即执行 git add 与 git commit 完成候选交付（切勿继续空转耗尽 8 次请求上限）"
    elif target_gate_reason:
        next_step = f"{target_gate_reason}；修复后在同一条命令中串联 python3 -B .local/self_check.py && git add ... && git commit 提交"
    else:
        next_step = "FAILED: 请修复上述问题后，在同一条命令中串联 python3 -B .local/self_check.py && git add ... && git commit 提交"
    if uncalled_helpers:
        next_step += f"；注意：检测到已定义但未在 answer() 中调用的辅助函数 {uncalled_helpers}，请检查是否漏挂载"
    if has_target_error or guard_errors or memory_error:
        next_step += "；注意：检测到模块内部运行时异常（见 module_error / memory_error），请修复异常报错"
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
