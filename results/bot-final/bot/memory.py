"""对话状态共享记忆：只从用户轮（history[0::2]）抽取事实，供各子模块复用。"""
from __future__ import annotations

import re

_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(元|块钱|块|吨|度|升|公斤|斤|公里|千米|千瓦时)")
_SPLIT_RE = re.compile(r"平摊|均摊|分摊|对半|AA|一人一半|各付|人均|各出")
_ASK_RE = re.compile(r"[?？]|多少|几|一共|总共|合计|合起来|加起来|算上|总价|总和")


def user_turns(history):
    """用户发言只出现在偶数下标，助手回复在奇数下标。"""
    return [str(t) for t in tuple(history or ())[0::2]]


def _numbers(text):
    return [(float(m.group(1)), m.group(2)) for m in _NUM_RE.finditer(text)]


def observe(history):
    turns = tuple(history or ())
    users = user_turns(turns)
    prior = users[:-1]
    last = users[-1] if users else ""
    amounts = []
    for turn in prior:
        for value, unit in _numbers(turn):
            amounts.append({"value": value, "unit": unit, "money": unit in ("元", "块钱", "块")})
    facts = {
        "user_turns": users,
        "prior_user_turns": prior,
        "amounts": amounts,
        "money_total": sum(a["value"] for a in amounts if a["money"]),
        "split": any(_SPLIT_RE.search(turn) for turn in users),
        "is_question": bool(last and _ASK_RE.search(last)),
        "turn_count": len(turns),
    }
    return {"user_turns": users, "facts": facts}
