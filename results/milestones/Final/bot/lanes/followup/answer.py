"""多轮改口撤回：前段"主选＋备选"成对出现，后续用户轮改选备选或把改动作废，末轮追问最终值。

只读用户轮（history[0::2]）。取值不靠名词表：以《…》标题与数字+量词后缀两类
具体取值 token 为锚点，按"同一大分句内成对出现主选/备选"定位目标槽位，
再按改口/撤回的句法标记在后续用户轮里覆盖取值。
命中明确结构规则返回 1.0，其余情况返回 None 让路（指代消解、约束筛选、核算另席处理）。
"""
from __future__ import annotations

import re

_ASK = re.compile(r"[?？]|哪|什么|啥")
_TOTAL = re.compile(r"多少|一共|总共|合计|加起来|加总|合起来|平摊|均摊|分摊|人均|总计|算算|算一下")
_REVERT = re.compile(
    r"撤回|作废|撤销|收回|反悔|不算数|不算了|不作数|回到|恢复|原来那|按原来|"
    r"不换了|不改了|换回原来|还是原来"
)
_CHANGE = re.compile(
    r"改成|改到|改去|改为|改练|改用|改选|改订|换成|换到|换为|调成|调到|"
    r"就用|按备选|按新|定为|定成|定了|选备选|按这个新"
)
_SEG = re.compile(r"[；;。！!？?\n]+")
_SUB = re.compile(r"[，,、：:]+")
_TITLE = re.compile(r"《([^》]{1,20})》")
_NUM = re.compile(r"(\d{2,4})\s*(室|号|号房|房|教室|厅)?")
_NUM_TAIL_BAD = re.compile(r"^\s*(元|块|个|件|支|份|人|斤|米|分钟|小时|天|晚|点|楼|楼栋)")
_VERB = r"(?:最后|最终|到底|究竟)?(?:要|应该|应当|得|该)?(?:写|填|登记|记录|记|报|用|选|定|订|留|发给|报给)"
_WH = r"(?:哪|什么|啥)"
_OPTION_MARK = re.compile(r"备选|候选|另一个|其次|或者|可选|二是|二是|二是|第二|替补")


def _values(text):
    """抽具体取值 token：{key: 比较用键, disp: 展示文本, start, end}。"""
    text = str(text)
    out = []
    for m in _TITLE.finditer(text):
        out.append({"key": m.group(1), "disp": f"《{m.group(1)}》",
                    "start": m.start(), "end": m.end(), "title": True})
    for m in _NUM.finditer(text):
        tail = text[m.end():m.end() + 3]
        if _NUM_TAIL_BAD.match(tail):
            continue
        suffix = m.group(2) or ""
        out.append({"key": m.group(1), "disp": m.group(1) + suffix,
                    "start": m.start(), "end": m.end(), "title": False})
    out.sort(key=lambda v: v["start"])
    return out


def _without_values(seg):
    vals = _values(seg)
    if not vals:
        return str(seg)
    kept, pos = [], 0
    for v in vals:
        kept.append(str(seg)[pos:v["start"]])
        pos = v["end"]
    kept.append(str(seg)[pos:])
    return "".join(kept)


def _lcs(a, b):
    """最长公共子串长度，用于核对提问主题与大分句主题是否同一件事。"""
    best = 0
    a, b = str(a), str(b)
    prev = [0] * (len(b) + 1)
    for ch in a:
        cur = [0] * (len(b) + 1)
        for j, other in enumerate(b, start=1):
            if ch == other:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
        prev = cur
    return best


def _subject(question):
    """从末轮问句里取"被问的槽位主题"，如"录播间""周六排练的主打歌"。"""
    for clause in _SUB.split(str(question)):
        if not re.search(_WH, clause):
            continue
        m = re.search(r"^(.{2,16}?)" + _VERB + r"(?:上|入|成|进)?(?:哪|什么|啥|几)", clause)
        if m:
            return m.group(1)
        m = re.search(r"^(.{2,16}?)" + _WH, clause)
        if m:
            return m.group(1)
    return None


def _target_slot(users, question):
    """定位"主选＋备选"成对出现的大分句，返回 (主题串, 主选, [备选...])。"""
    found = []
    for turn in users[:-1]:
        for seg in _SEG.split(str(turn)):
            seg = seg.strip()
            if not seg:
                continue
            vals = _values(seg)
            keys = []
            for v in vals:
                if v["key"] not in keys:
                    keys.append(v["key"])
            if len(keys) < 2:
                continue
            if not _OPTION_MARK.search(seg):
                continue
            found.append((seg, [v for v in vals if v["key"] in keys]))
    if not found:
        return None
    subject = _subject(question)
    if not subject:
        return None
    best = None
    for seg, vals in found:
        core = _without_values(seg)
        if _lcs(subject, core) >= 2:
            if best is None or _lcs(subject, core) > best[0]:
                best = (_lcs(subject, core), seg, vals)
    if best is None:
        return None
    _score, seg, vals = best
    seen, ordered = set(), []
    for v in vals:
        if v["key"] in seen:
            continue
        seen.add(v["key"])
        ordered.append(v)
    return {"subject": subject, "seg": seg, "primary": ordered[0],
            "alternates": ordered[1:]}


def _is_question_clause(clause):
    return bool(re.search(r"[?？]|多少|怎么|哪|什么|啥|吗|呢", clause))


def answer(history, memory=None):
    try:
        turns = tuple(history or ())
    except TypeError:
        return None
    if len(turns) < 2:
        return None
    raw_users = [str(t) for t in turns[0::2]]
    users = [t for t in raw_users if t.strip()]
    if len(users) < 2:
        return None
    last = users[-1].strip()
    if not last or not re.search(r"[?？]|哪|什么|啥", last):
        return None
    if _TOTAL.search(last):
        return None
    if re.search(r"[：:]", last) and len(_values(last)) >= 2:
        return None
    slot = _target_slot(users, last)
    if slot is None:
        return None

    committed = slot["primary"]
    stack = []
    changed = False
    reverted = False
    for turn in users[1:]:
        turn = str(turn)
        if _REVERT.search(turn):
            if stack:
                committed = stack.pop()
            else:
                committed = slot["primary"]
            reverted = True
            changed = True
            continue
        for clause in _SUB.split(turn):
            clause = clause.strip()
            if not clause:
                continue
            if _is_question_clause(clause):
                continue
            if not _CHANGE.search(clause):
                continue
            vals = _values(clause)
            if not vals:
                continue
            pick = vals[-1]
            if pick["key"] == committed["key"]:
                continue
            stack.append(committed)
            committed = pick
            changed = True
    if not changed:
        return None

    subject = slot["subject"].strip("的了 ")
    if not subject:
        subject = "这件事"
    if reverted and committed["key"] == slot["primary"]["key"]:
        return (1.0, f"按您撤回后的最终安排，{subject}还是{slot['primary']['disp']}。")
    return (1.0, f"按您新敲定的安排，{subject}最终是{committed['disp']}。")
