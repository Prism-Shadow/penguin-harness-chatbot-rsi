"""多轮指代/选型消解：前文并列方案 + 用户选定其一 + 末轮追问该项细节。"""
from __future__ import annotations

import re

_ASK_RE = re.compile(r"[?？]|哪|什么|啥|多少|几|怎么|多久|多长|什么时候|吗|呢|能不能|是否|多少")
_BLOCK_RE = re.compile(
    r"改成|换成|换到|换回|改选|改订|改去|改到|改为|改主意|改口|撤回|撤销|取消|反悔|"
    r"不想要了|不要了|算了|推翻|重新选|冲突|变动|耽误|赶不上"
)
_LEAD_RE = re.compile(r"两|几[条种款个]|几种|几个|选项|方案|规格|路线|款式|要么|或者|任选|二选一")
_SEG_SPLIT = re.compile(r"[；;。!！\n]")
_COLON = re.compile(r"[：:]")
_SUB_SPLIT = re.compile(r"[，,]")
_TRIM = " \t　、，,。；;"


def _norm(text):
    return str(text).strip(_TRIM)


def _bigrams(text):
    text = _norm(text)
    return {text[i:i + 2] for i in range(len(text) - 1)}


def _options(turn):
    """把一轮陈述拆成并列方案 [(身份, 细节), ...]；不足两项或身份重复则不成立。"""
    opts = []
    for seg in _SEG_SPLIT.split(str(turn)):
        seg = seg.strip()
        if not seg:
            continue
        parts = [p for p in _COLON.split(seg) if p.strip()]
        body = parts[-1].strip() if len(parts) >= 2 else seg
        if "的话" in body:
            head, _, tail = body.partition("的话")
            ident = _norm(_COLON.split(head)[-1])
            detail = _norm(tail)
        else:
            subs = [s for s in _SUB_SPLIT.split(body) if s.strip()]
            if len(subs) < 2:
                continue
            ident = _norm(subs[0])
            detail = _norm("，".join(_norm(s) for s in subs))
            if detail == ident:
                continue
        if len(ident) < 2 or len(detail) < 2:
            continue
        if ident not in [o[0] for o in opts]:
            opts.append((ident, detail))
    return opts


def _choose(options, turns):
    """在方案之后的用户轮里找唯一命中的选定项；最近一次明确选定优先。"""
    picked = None
    for turn in turns:
        grams = _bigrams(turn)
        hits = [len(_bigrams(ident) & grams) for ident, _detail in options]
        top = max(hits)
        if top < 2:
            continue
        if hits.count(top) != 1:
            continue
        picked = hits.index(top)
    return picked


def answer(history, memory=None):
    try:
        turns = tuple(history or ())
    except TypeError:
        return None
    if len(turns) < 2:
        return None
    users = [str(t) for t in turns[0::2]]
    if len(users) < 2:
        return None
    last = _norm(users[-1])
    if not _ASK_RE.search(last):
        return None
    if _BLOCK_RE.search(last):
        return None
    for idx, turn in enumerate(users[:-1]):
        opts = _options(turn)
        if len(opts) < 2:
            continue
        if not (_LEAD_RE.search(str(turn)) or "的话" in str(turn)):
            continue
        picked = _choose(opts, users[idx + 1:])
        if picked is None:
            continue
        detail = opts[picked][1]
        if len(detail) < 2:
            continue
        return (1.0, f"按您选的那项来：{detail}。")
    return None
