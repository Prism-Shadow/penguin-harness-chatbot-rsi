"""多轮约束筛选：末轮并列候选方案 + 前文必要条件 => 唯一满足项。

只读用户轮（history[0::2]）：候选清单取自末轮，条件取自之前的用户轮。
无并列候选、条件无法唯一确定、或末轮属于改口/汇总/泛指指代时返回 None 让路。
"""
from __future__ import annotations

import re

_CAND_RE = re.compile(
    r"方案\s*[一二三四五六七八九十\d]+"
    r"|[一二三四五六七八九十]\s*号"
    r"|第[一二三四五六七八九十\d]+[个种款]"
)
_ASK_RE = re.compile(r"[?？]|哪个|哪种|哪款|哪一个|哪一|选谁|买哪|要哪|定哪|什么")
_DEFER_RE = re.compile(r"这个|那个|它|前者|后者|前一个|后一个|改口|撤回|不选|算了|改主意")
_SUM_RE = re.compile(r"一共|总共|合计|加起来|总和|总价|累计|总额|多少|几笔|分摊|均摊|平摊")
_REVISE_RE = re.compile(r"改成|换成|改为|不买|不要了|退掉|撤销|重新选|又改")

_REQ_RE = re.compile(
    r"(?:必须|务必|一定要|得要|只能)(?:要|是|选|买|用|得|改成|改为)?\s*"
    r"([^\s，。；、！？（）\(\),.;]{2,10})"
)
_FORBID_RE = re.compile(
    r"(?:不能|不得|不要|不想|不允许|严禁|绝对不|不吃|不喝|不买|别)"
    r"(?:有|含|带|要|吃|喝|买|用|再)?\s*"
    r"([^\s，。；、！？（）\(\),.;]{1,8})"
)
_BUDGET_RES = (
    re.compile(r"(?:不超过|不能超过|不得超过|不高于|最多|预算|控制在|顶多)\s*(\d+(?:\.\d+)?)"),
    re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块钱|块)\s*(?:以内|以下|之内)"),
)
_PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块钱|块)")
_TOKEN_SPLIT = re.compile(r"[、，,（）()。；;/]")
_NEG_PREFIX = re.compile(r"无|不含|没有|没|零|免|非|除|去掉|不要")
_TRAIL = "：:，,、；;。. 　已是为有包括"


def _user_turns(turns):
    return [str(t) for t in tuple(turns or ())[0::2]]


def _clean(text):
    return re.sub(r"\s+", "", text or "")


def _strip_tail(text):
    text = (text or "").strip()
    text = re.split(r"[。？?！!]", text)[0].strip()
    while text and text[-1] in _TRAIL:
        text = text[:-1].rstrip()
    return text


def _candidates(last):
    marks = [(m.start(), m.end(), _clean(m.group(0))) for m in _CAND_RE.finditer(last or "")]
    if len(marks) < 2:
        return []
    out = []
    for idx, (_, end, name) in enumerate(marks):
        stop = marks[idx + 1][0] if idx + 1 < len(marks) else len(last)
        seg = _strip_tail(last[end:stop])
        seg = re.sub(r"^(?:是|为|有|包括|叫)", "", seg).strip()
        out.append({"name": name, "text": _strip_tail(seg)})
    return out


_LEAD_VERB = re.compile(r"^(?:能|要|想|得|会|是|去|把)")


def _phrase(raw):
    """把要求短语归一：切到并列连词前，去掉残余情态动词与尾助词。"""
    raw = re.split(r"且|而且|并且|但是|但|再|，|,|不然|否则", raw)[0].strip()
    raw = _LEAD_VERB.sub("", raw)
    raw = raw.strip("的了")
    return raw


def _requirements(prior_text):
    reqs = []
    forbids = []
    for m in _REQ_RE.finditer(prior_text):
        kw = _phrase(m.group(1))
        kw = re.sub(r"^(?:要|是|得)", "", kw).strip("的")
        if kw[:1] in ("无", "不", "没", "免") and len(kw) >= 3:
            forbids.append(_phrase(kw[1:] if kw[:1] != "不" else kw[2:]))
            continue
        if len(kw) >= 2:
            reqs.append(kw)
    for m in _FORBID_RE.finditer(prior_text):
        raw = _phrase(re.split(r"的", m.group(1))[-1])
        raw = re.sub(r"^(?:能|含|有|带|吃|喝|买|用|再|得要|是|会|想|加)", "", raw).strip("的")
        if not raw or re.search(r"\d|超过|多于|高于|少于|低于|便宜|贵", raw):
            continue
        forbids.append(raw)
        if raw.endswith("子") and len(raw) > 1:
            forbids.append(raw[:-1])
    budgets = [float(v) for rx in _BUDGET_RES for v in rx.findall(prior_text)]
    return [r for r in dict.fromkeys(reqs) if r], [f for f in dict.fromkeys(forbids) if f], budgets


def _token_match(kw, text):
    if kw in text:
        return True
    for tok in _TOKEN_SPLIT.split(text):
        tok = tok.strip(" 　")
        if len(tok) >= 2 and tok in kw:
            return True
    return False


def _positive_hit(text, kw):
    start = 0
    while True:
        idx = text.find(kw, start)
        if idx < 0:
            return False
        if not _NEG_PREFIX.search(text[max(0, idx - 2):idx]):
            return True
        start = idx + len(kw)


def _price(text):
    m = _PRICE_RE.search(text)
    return float(m.group(1)) if m else None


def _satisfies(cand, reqs, forbids, budgets):
    text = cand["text"]
    if any(not _token_match(kw, text) for kw in reqs):
        return False
    if any(_positive_hit(text, kw) for kw in forbids):
        return False
    if budgets:
        price = _price(text)
        if price is None or price > min(budgets):
            return False
    return True


def _select(turns):
    users = _user_turns(turns)
    if len(users) < 2:
        return None
    last = users[-1]
    if not _ASK_RE.search(last):
        return None
    if _DEFER_RE.search(last) or _SUM_RE.search(last) or _REVISE_RE.search(last):
        return None
    cands = _candidates(last)
    if len(cands) < 2:
        return None
    reqs, forbids, budgets = _requirements("。".join(users[:-1]))
    if not (reqs or forbids or budgets):
        reqs2, forbids2, budgets2 = _requirements(re.sub(_CAND_RE, "【", last))
        reqs, forbids, budgets = reqs2, forbids2, budgets2
        if not (reqs or forbids or budgets):
            return None
    hits = [c for c in cands if _satisfies(c, reqs, forbids, budgets)]
    if len(hits) != 1:
        return None
    return hits[0], cands


def _verb(last):
    for word in ("定", "买", "用", "挑"):
        if word in last:
            return word
    return "选"


def analyze(turns):
    """并入 memory['facts']：候选方案清单与唯一命中项。"""
    if len(tuple(turns or ())) < 2:
        return None
    users = _user_turns(turns)
    if not users:
        return None
    cands = _candidates(users[-1])
    if len(cands) < 2:
        return None
    picked = _select(turns)
    return {
        "candidates": [c["name"] for c in cands],
        "picked": picked[0]["name"] if picked else None,
    }


def answer(turns, memory=None):
    if len(tuple(turns or ())) < 2:
        return None
    picked = _select(turns)
    if not picked:
        return None
    cand, _cands = picked
    name = cand["name"]
    detail = _strip_tail(cand["text"])
    users = _user_turns(turns)
    verb = _verb(users[-1])
    if detail:
        text = f"您只能{verb}{name}：{detail}。"
    else:
        text = f"您只能{verb}{name}。"
    return 1.0, text
