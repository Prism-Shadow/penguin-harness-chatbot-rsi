"""按前文档位/选项表定位：末轮问地点或价格时，用用户已交代的属性命中唯一档位。

只把助手轮里的「条件 + 数值/去向」当档位表，用户轮里只取金额与属性短词，
不依赖具体人名、商品名或房间号，换数值、换物件同样适用。
命中明确结构规则返回 1.0；条件不足时交还其他席位。
"""
from __future__ import annotations

import re

_CLS_RE = re.compile(r"[，,。；;：:！!？?\n]+")
_INTERROG_RE = re.compile(r"[?？]|多少|几|哪|什么|啥")

# 档位表里的数值：金额上下限写法，以及每量词单价写法。
_TH_UNDER = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块|万)?\s*(?:以内|以下|之内)")
_TH_OVER = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块|万)?\s*(?:以上|及以上|开外)")
_TH_OVER_KW = re.compile(r"(?:达到或超过|超过|高于|满)\s*(\d+(?:\.\d+)?)\s*(?:元|块|万)")
_PER_RE = re.compile(r"每\s*(本|个|份|件|次|人|张|斤|箱|套|天|晚|小时|平)[^，,。；;]{0,4}?"
                     r"(\d+(?:\.\d+)?)\s*元")

_DEST_RE = re.compile(r"(?:交到|交至|交去|交|送到|送交|送去|送|放到|递给|去|到)\s*"
                      r"([\u4e00-\u9fa5A-Za-z0-9]{1,6}?(?:室|房间|会议室|窗口|柜台|楼|层|号台|站点|处))")
_MONEY_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块钱|块|万)")

_ASK_PLACE = re.compile(r"哪|什么|啥")
_ASK_PRICE = re.compile(r"多少|几|价格|收费|费用|贵")


def _fmt(value):
    return str(int(value)) if abs(value - int(value)) < 1e-9 else str(value)


def _split(text):
    return [part.strip() for part in _CLS_RE.split(text) if part.strip()]


def _bigrams(text):
    clean = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", text)
    return {clean[i:i + 2] for i in range(len(clean) - 1)}


# ---------------------------------------------------------------- 数值档位表

def _threshold_bands(assistants):
    under, over = {}, {}
    for text in assistants:
        for cl in _split(text):
            m = _TH_UNDER.search(cl)
            if m:
                key = float(m.group(1))
                under.setdefault(key, _DEST_RE.search(cl).group(1) if _DEST_RE.search(cl) else None)
            m = _TH_OVER.search(cl) or _TH_OVER_KW.search(cl)
            if m:
                key = float(m.group(1))
                over.setdefault(key, _DEST_RE.search(cl).group(1) if _DEST_RE.search(cl) else None)
    for key in sorted(under):
        if key in over and (under[key] or over[key]):
            low, high = under[key], over.get(key)
            if high is None:
                # 反查：另一侧「以上/超过」写法
                continue
            return key, low, high
    return None


def _user_money(users):
    values = []
    for turn in users:
        for m in _MONEY_RE.finditer(turn):
            values.append(float(m.group(1)))
    return values


def _band_by_money(users, last, assistants):
    band = _threshold_bands(assistants)
    if band is None:
        return None
    key, low_dest, high_dest = band
    if not _INTERROG_RE.search(last) or not _ASK_PLACE.search(last):
        if not re.search(r"交|送|去|放", last):
            return None
    money = _user_money(users)
    if not money:
        return (1.0, f"您这笔的总金额是多少呢？我按{_fmt(key)}元的档位帮您对一下。")
    value = money[-1]
    if value >= key:
        dest, side = high_dest, "及以上"
    else:
        dest, side = low_dest, "以内"
    if not dest:
        return None
    note = f"您这笔一共{_fmt(value)}元，在{_fmt(key)}元{side}，" if value else ""
    return (1.0, f"{note}交到{dest}就行。")


# ---------------------------------------------------------------- 属性档位表

def _per_unit_options(assistants):
    options = []
    for text in assistants:
        for cl in _split(text):
            m = _PER_RE.search(cl)
            if not m:
                continue
            descr = cl[:m.start()]
            descr = re.sub(r"^.*?(?:：|:|，|,|；|;)", "", descr).strip()
            descr = re.sub(r"^(?:普通|另外|还有|以及|或者|和|或)", "", descr).strip()
            if len(descr) < 2:
                continue
            options.append({"descr": descr, "unit": m.group(1),
                            "price": float(m.group(2))})
    if len(options) < 2:
        return None
    units = {opt["unit"] for opt in options}
    prices = {opt["price"] for opt in options}
    if len(units) != 1 or len(prices) < 2:
        return None
    return options


def _band_by_attribute(users, last, assistants):
    options = _per_unit_options(assistants)
    if options is None:
        return None
    if not _INTERROG_RE.search(last) or not _ASK_PRICE.search(last):
        return None
    context = "".join(users)
    scored = []
    for opt in options:
        overlap = len(_bigrams(opt["descr"]) & _bigrams(context))
        scored.append((overlap, opt))
    scored.sort(key=lambda item: -(item[0] * 1000 + len(_bigrams(item[1]["descr"]))))
    best_hit, best = scored[0]
    runner = scored[1][0] if len(scored) > 1 else 0
    if best_hit >= 1 and best_hit > runner:
        return (1.0, f"按{best['descr']}来算，每{best['unit']}{_fmt(best['price'])}元。")
    if best_hit == 0:
        names = []
        for opt in options:
            if opt["descr"] not in names:
                names.append(opt["descr"])
        if len(names) < 2:
            return None
        listed = "、".join(names[:-1]) + "还是" + names[-1]
        return (1.0, f"您这边要的是{listed}呢？我按对应的价目给您算。")
    return None


# ---------------------------------------------------------------- 入口

def answer(history, memory=None):
    try:
        turns = tuple(history or ())
    except TypeError:
        return None
    if len(turns) < 2:
        return None
    users = [str(t) for t in turns[0::2]]
    assistants = [str(t) for t in turns[1::2]]
    if not users or not assistants:
        return None
    last = users[-1]
    if not _INTERROG_RE.search(last):
        return None

    if not _ASK_PRICE.search(last) or _ASK_PLACE.search(last):
        band = _band_by_money(users, last, assistants)
        if band:
            return band
    attr = _band_by_attribute(users, last, assistants)
    if attr:
        return attr
    if _ASK_PRICE.search(last):
        return _band_by_money(users, last, assistants)
    return None
