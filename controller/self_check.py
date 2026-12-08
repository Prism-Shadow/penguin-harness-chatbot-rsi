"""Workspace-local public self-check run before an Agent commits a candidate."""
from importlib import import_module
from importlib.util import find_spec
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "bot"))

from bot import Bot
from rule_score import grade, read


def run_dialogue(history):
    bot = Bot()
    reply = bot.reply(list(history))
    module = getattr(bot, "last_module", "bot")
    if not isinstance(reply, str) or len(reply) > 1500:
        return reply, module, False, "empty_or_excessive"
    return reply, module, True, None


def main():
    spec = read(HERE / "cases.json")
    role = spec.get("role")
    memory_ok = True
    if role == "dialogue_state" or find_spec("memory") is not None:
        if find_spec("memory") is None:
            memory_ok = False
        else:
            mem_mod = import_module("memory")
            for case in (*spec.get("targets", ()), *spec.get("guards", ())):
                observed = mem_mod.observe(tuple(case["history"] + [case["prompt"]]))
                if not isinstance(observed, dict):
                    memory_ok = False
                    break
    regressed, intercepted, targets = [], [], []
    for case in spec.get("guards", ()):
        reply, module, valid, err = run_dialogue(case["history"] + [case["prompt"]])
        passed, reason = grade(case, reply) if valid else (False, err)
        if not passed:
            item = {"id": case["id"], "reason": reason, "module": module,
                    "before_module": case.get("module"), "reply": str(reply)[:160]}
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
    for case in spec.get("targets", ()):
        reply, module, valid, err = run_dialogue(case["history"] + [case["prompt"]])
        passed, reason = grade(case, reply) if valid else (False, err)
        targets.append({"id": case["id"], "pass": passed, "reason": reason,
                        "module": module, "reply": str(reply)[:160]})
    guards_total = len(spec.get("guards", ())) + len(passed_checks)
    targets_passed = sum(1 for item in targets if item["pass"])
    ok = memory_ok and not regressed and (role == "dialogue_state" or not targets or targets_passed > 0)
    summary = {
        "ok": ok,
        "memory_ok": memory_ok,
        "guards_passed": guards_total - len(regressed),
        "guards_total": guards_total,
        "targets_passed": targets_passed,
        "targets_total": len(targets),
        "regressed": regressed,
        "intercepted": intercepted,
        "targets": targets,
        "next_step": ("PASSED: 若本轮尚未提交，请立即执行 git add 与 git commit 完成候选交付（切勿继续空转耗尽 8 次请求上限）"
                      if ok else "FAILED: 请修复上述问题后，在同一条命令中串联 python3 -B .local/self_check.py && git add ... && git commit 提交"),
    }
    print(json.dumps(summary, ensure_ascii=False))
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
