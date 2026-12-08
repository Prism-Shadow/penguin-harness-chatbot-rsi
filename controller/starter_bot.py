"""Fixed plumbing installed into the otherwise empty B0; it has no reply rules."""
from importlib import import_module
from importlib.util import find_spec
from types import MappingProxyType


ORDER = ("formatting", "reasoning", "followup", "knowledge", "answer_routing")


class Bot:
    last_module = "fallback"

    def reply(self, history):
        self.last_module = "fallback"
        turns = tuple(history)
        if not turns:
            return "暂时无法作答。"
        memory = {"turns": turns, "topic": None, "facts": {}}
        if find_spec("memory") is not None:
            memory.update(import_module("memory").observe(turns))
        memory["turns"] = turns
        view = MappingProxyType(memory)
        for name in ORDER:
            if find_spec(name) is not None:
                reply = import_module(name).answer(turns, view)
                if reply is not None:
                    self.last_module = name
                    return reply
        return "暂时无法作答。"
