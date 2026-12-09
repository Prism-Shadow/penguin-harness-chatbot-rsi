"""Execute exported candidate code with only a dialogue stream and an isolated Python runtime."""
from importlib import import_module
from importlib.util import find_spec
import json
import sys

import bot as bot_mod
from bot import Bot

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


def main():
    request = json.load(sys.stdin)
    answers, routed = [], []
    memory_active = False
    has_memory = find_spec("memory") is not None
    mem_mod = None
    if has_memory:
        try:
            mem_mod = import_module("memory")
        except Exception:
            mem_mod = None
    for history in request["fixed"]:
        if not memory_active:
            observed = None
            if callable(_OBSERVE_MEMORY):
                try:
                    observed, _ = _OBSERVE_MEMORY(tuple(history))
                except Exception:
                    observed = None
            elif mem_mod is not None:
                try:
                    observed = mem_mod.observe(tuple(history))
                except Exception:
                    observed = None
            if _is_memory_active(observed):
                memory_active = True
        bot = Bot()
        answers.append(bot.reply(history.copy()))
        routed.append(getattr(bot, "last_module", "bot"))
    live = []
    for users in request["live"]:
        bot, history, replies = Bot(), [], []
        for user in users:
            history.append(user)
            reply = bot.reply(history.copy())
            replies.append(reply)
            history.append(reply)
        live.append(replies)
    if any(not isinstance(text, str) or len(text) > 1500 for text in answers + [r for turns in live for r in turns]):
        raise ValueError("Malformed or excessive reply")
    if any(not isinstance(name, str) or not name or len(name) > 64 for name in routed):
        raise ValueError("Malformed route attribution")
    json.dump({"fixed": answers, "live": live, "routed": routed, "memory_active": memory_active},
              sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
