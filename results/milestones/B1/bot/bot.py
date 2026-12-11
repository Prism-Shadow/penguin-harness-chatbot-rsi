"""Fixed plumbing installed into the otherwise empty B0; it has no reply rules."""
from importlib import import_module
from importlib.util import find_spec
import math
from pathlib import Path
import sys
from types import MappingProxyType

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
__path__ = [_HERE]

ORDER = ("formatting", "reasoning", "followup", "knowledge", "answer_routing")


def _unpack(raw):
    if raw is None:
        return None
    if isinstance(raw, str):
        if not raw:
            raise TypeError("reply must be a non-empty str")
        return 1.0, raw
    if isinstance(raw, tuple) and len(raw) == 2:
        score, reply = raw
    elif isinstance(raw, dict) and "score" in raw and "reply" in raw:
        score, reply = raw["score"], raw["reply"]
    else:
        raise TypeError("answer() must return str, (score, reply), {'score': score, 'reply': reply}, or None")
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) or score <= 0:
        raise TypeError("confidence score must be a positive finite int or float")
    if not isinstance(reply, str) or not reply:
        raise TypeError("reply must be a non-empty str")
    return float(score), reply


def observe_memory(turns):
    user_turns = turns[0::2]
    memory = {"turns": turns, "user_turns": user_turns, "topic": None, "facts": {}}
    last_error = None
    if find_spec("memory") is not None:
        try:
            observed = import_module("memory").observe(turns)
        except Exception as exc:
            last_error = f"memory: {type(exc).__name__}: {exc}"
            observed = None
        if isinstance(observed, dict):
            memory.update(observed)
    if not isinstance(memory.get("facts"), dict):
        memory["facts"] = {}
    else:
        memory["facts"] = dict(memory["facts"])
    ds_dir = Path(_HERE) / "lanes" / "dialogue_state"
    if ds_dir.is_dir():
        for sub_path in sorted(ds_dir.glob("*.py")):
            if sub_path.name.startswith("_"):
                continue
            mod_name = f"lanes.dialogue_state.{sub_path.stem}"
            try:
                sub_mod = import_module(mod_name)
                fn = getattr(sub_mod, "observe", None) or getattr(sub_mod, "analyze", None)
                sub_obs = fn(turns) if callable(fn) else None
            except Exception as exc:
                last_error = f"{mod_name}: {type(exc).__name__}: {exc}"
                sub_obs = None
            if isinstance(sub_obs, dict) and any(bool(v) for v in sub_obs.values()):
                memory["facts"][sub_path.stem] = sub_obs
    memory["turns"] = turns
    memory["user_turns"] = user_turns
    return memory, last_error


class Bot:
    last_module = "fallback"
    last_score = 0.0
    last_error = None

    def reply(self, history):
        self.last_module = "fallback"
        self.last_score = 0.0
        self.last_error = None
        turns = tuple(history)
        if not turns:
            return "暂时无法作答。"
        memory, mem_err = observe_memory(turns)
        if mem_err is not None:
            self.last_error = mem_err
        view = MappingProxyType(memory)
        candidates = []
        base_dir = Path(_HERE)
        for index, name in enumerate(ORDER):
            lane_dir = base_dir / "lanes" / name
            if lane_dir.is_dir():
                for sub_idx, sub_path in enumerate(sorted(lane_dir.glob("*.py")), start=1):
                    if sub_path.name.startswith("_"):
                        continue
                    mod_name = f"lanes.{name}.{sub_path.stem}"
                    try:
                        sub_mod = import_module(mod_name)
                        fn = getattr(sub_mod, "answer", None)
                        parsed = _unpack(fn(turns, view)) if callable(fn) else None
                    except Exception as exc:
                        self.last_error = f"{mod_name}: {type(exc).__name__}: {exc}"
                        parsed = None
                    if parsed is not None:
                        score, text = parsed
                        candidates.append((score, -index, -500 - sub_idx, name, text))
            if find_spec(name) is not None:
                try:
                    parsed = _unpack(import_module(name).answer(turns, view))
                except Exception as exc:
                    self.last_error = f"{name}: {type(exc).__name__}: {exc}"
                    parsed = None
                if parsed is not None:
                    score, text = parsed
                    candidates.append((score, -index, -999, name, text))
        ds_dir = base_dir / "lanes" / "dialogue_state"
        if ds_dir.is_dir():
            ds_index = ORDER.index("followup") if "followup" in ORDER else len(ORDER)
            for sub_idx, sub_path in enumerate(sorted(ds_dir.glob("*.py")), start=1):
                if sub_path.name.startswith("_"):
                    continue
                mod_name = f"lanes.dialogue_state.{sub_path.stem}"
                try:
                    sub_mod = import_module(mod_name)
                    fn = getattr(sub_mod, "answer", None)
                    parsed = _unpack(fn(turns, view)) if callable(fn) else None
                except Exception as exc:
                    self.last_error = f"{mod_name}: {type(exc).__name__}: {exc}"
                    parsed = None
                if parsed is not None:
                    score, text = parsed
                    candidates.append((score, -ds_index, -sub_idx, "dialogue_state", text))
        if candidates:
            score, _, _, name, text = max(candidates, key=lambda item: (item[0], item[1], item[2]))
            self.last_module = name
            self.last_score = score
            return text
        return "暂时无法作答。"
