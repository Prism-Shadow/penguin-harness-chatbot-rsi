"""多轮合并计算：跨用户轮累加同类数量，再按「每单位换算率」或「数量×单价」核算。

入口只处理 len(history) >= 2 且末轮为明确提问句的情形，命中统一返回 1.0 分。
数据只取自用户轮 history[0::2]（末轮提问除外），助手回复里的数字一律不参与累加。
规则只依赖计量单位、单位换算率、单价槽位与库存/更正词，不绑定具体物品名或数值。
"""
from __future__ import annotations

import re

_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000}

_NUM = r"(?:[0-9]+(?:\.[0-9]+)?|[零一二三四五六七八九十百千两]+)"

_ASK_RE = re.compile(
    r"[?？]|多少|几(?:个|颗|件|元|块|升|斤|人|天|次|份|包|盒)|总共|一共|合计|"
    r"加起来|合起来|总价|总算|要花|花多")

_UNIT_ALIASES = {"平方米": "平米", "平方": "平米", "㎡": "平米"}
_AREA_UNITS = "平米|平方米|平方"
_MASS_UNITS = "公斤|千克|斤|吨"
_LEN_UNITS = "公里|千米|米|厘米"
_VOL_UNITS = "升|毫升"
_TIME_UNITS = "小时|分钟|天"
_COUNT_UNITS = "个|颗|件|片|份|包|盒|套|条|双|只"

_QTY_UNIT = "|".join((_AREA_UNITS, _MASS_UNITS, _LEN_UNITS, _VOL_UNITS,
                      _TIME_UNITS, _COUNT_UNITS))

_SENT_SPLIT_RE = re.compile(r"[。；;!！?？，,\n]+")
_FIX_RE = re.compile(r"其实|改成|改为|更正|应该是|算错|说错|不是.{0,8}?是|重新量|重新算")

# 「每升乳胶漆刚好能刷5平米」这类单位换算率：分母是每份单位，分子是该单位能干的量。
_RATE_RE = re.compile(
    r"每\s*(?P<den>%s)\s*[^。；;，,0-9]{0,16}?(?P<rate>%s)\s*(?P<unit>%s)"
    % (_QTY_UNIT, _NUM, _QTY_UNIT))
_QTY_RE = re.compile(r"(?P<num>%s)\s*(?P<unit>%s)" % (_NUM, _QTY_UNIT))

# 「2块钱一颗」这类单价槽位，数量在别处给出。
_PRICE_RE = re.compile(
    r"(?P<price>%s)\s*(?:元|块钱|块)\s*(?:一|每|/)\s*(?P<q>%s)" % (_NUM, _COUNT_UNITS))
_MONEY_ASK_RE = re.compile(r"元|块钱|块|钱|花费|花多少|总价")

_STOCK_RE = re.compile(r"剩下|剩余|库存|找到|还剩|留着|抵扣|可以直接用|不用买|已有|现成|有存货")
_NEG_RE = re.compile(r"都没有|没有|一颗也没|一个也没|零|不够|用光了|用完了")


def _cn_to_int(text):
    if not text:
        return None
    if re.fullmatch(r"[0-9]+", text):
        return int(text)
    total, current = 0, 0
    for ch in text:
        if ch in _CN_DIGITS:
            current = _CN_DIGITS[ch]
        elif ch in _CN_UNITS:
            unit = _CN_UNITS[ch]
            if current == 0:
                current = 1
            total += current * unit
            current = 0
        else:
            return None
    return total + current


def _value(token):
    if not token:
        return None
    token = token.strip()
    if not token:
        return None
    try:
        return float(token)
    except ValueError:
        pass
    number = _cn_to_int(token)
    return float(number) if number is not None else None


def _fmt(value):
    value = round(float(value) + 1e-9, 6)
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return ("%.2f" % value).rstrip("0").rstrip(".")


def _unit_of(text):
    return _UNIT_ALIASES.get(text, text)


def _prior_sentences(history):
    """用户轮（偶数下标）里的陈述句，去掉末轮提问，按标点切成短句。"""
    users = [str(t) for t in tuple(history or ())[0::2]]
    prior = users[:-1]
    out = []
    for turn in prior:
        for sent in _SENT_SPLIT_RE.split(turn):
            sent = sent.strip()
            if sent:
                out.append(sent)
    return out


# ---------------------------------------------------------------- ① 单位换算率合并

def _solve_rate(history):
    sentences = _prior_sentences(history)
    rate = None
    for sent in sentences:
        match = _RATE_RE.search(sent)
        if not match:
            continue
        value = _value(match.group("rate"))
        if value and value > 0:
            rate = {"den": _unit_of(match.group("den")), "rate": value,
                    "unit": _unit_of(match.group("unit"))}
            break
    if rate is None:
        return None
    unit = rate["unit"]
    amounts = []
    for sent in sentences:
        if "每" in sent:
            continue
        for match in _QTY_RE.finditer(sent):
            if _unit_of(match.group("unit")) != unit:
                continue
            value = _value(match.group("num"))
            if value is None or value <= 0:
                continue
            if _FIX_RE.search(sent) and amounts:
                for index in range(len(amounts) - 1, -1, -1):
                    if amounts[index][1] == unit:
                        amounts[index] = (value, unit)
                        break
                else:
                    amounts.append((value, unit))
            else:
                amounts.append((value, unit))
    total = sum(value for value, _ in amounts)
    if len(amounts) < 2 or total <= 0:
        return None
    result = total / rate["rate"]
    return "这些加在一起共%s%s，按每%s%s%s算，一共要用%s%s。" % (
        _fmt(total), unit, rate["den"], _fmt(rate["rate"]), unit,
        _fmt(result), rate["den"])


# ---------------------------------------------------------------- ② 数量×单价（含库存抵扣）

def _price_entries(sentences):
    entries = []
    for sent in sentences:
        if "每" in sent:
            continue
        match = _PRICE_RE.search(sent)
        if not match:
            continue
        price = _value(match.group("price"))
        if price is None or price <= 0:
            continue
        noun = ""
        for part in re.split(r"在|是|卖|为|单价|按|要|价|的", sent[:match.start()]):
            part = part.strip(" 第、而且还有另有我另外")
            if part:
                noun = part
                break
        if not noun:
            continue
        entries.append({"price": price, "q": match.group("q"), "noun": noun})
    return entries


def _match_entry(entries, sent):
    best = None
    for entry in entries:
        if entry["noun"] and entry["noun"] in sent:
            if best is None or len(entry["noun"]) > len(best["noun"]):
                best = entry
    return best


def _solve_unit_price(history):
    sentences = _prior_sentences(history)
    if not sentences:
        return None
    entries = _price_entries(sentences)
    if len(entries) < 2:
        return None
    items = []
    for entry in entries:
        entry["need"] = 0.0
        items.append(entry)
    found_qty = 0
    for sent in sentences:
        if _STOCK_RE.search(sent) or _NEG_RE.search(sent) or "每" in sent:
            continue
        entry = _match_entry(items, sent)
        if entry is None:
            continue
        # 单价短语里的「一颗」不是数量，先记下价格片段的区间再跳过。
        price_spans = [(m.start(), m.end()) for m in _PRICE_RE.finditer(sent)]
        for match in _QTY_RE.finditer(sent):
            if any(lo <= match.start() < hi for lo, hi in price_spans):
                continue
            if match.group("unit") not in entry["q"]:
                continue
            value = _value(match.group("num"))
            if value is None or value <= 0:
                continue
            if _FIX_RE.search(sent):
                entry["need"] = value
            else:
                entry["need"] += value
            entry["q"] = match.group("unit")
            found_qty += 1
            break
    if found_qty < 2:
        return None
    deducted = 0
    for sent in sentences:
        if not _STOCK_RE.search(sent) or _NEG_RE.search(sent):
            continue
        entry = _match_entry(items, sent)
        if entry is None:
            continue
        for match in _QTY_RE.finditer(sent):
            if match.group("unit") not in entry["q"]:
                continue
            value = _value(match.group("num"))
            if value is None or value <= 0:
                continue
            entry["need"] = max(entry["need"] - value, 0.0)
            deducted += 1
            break
    total = sum(entry["need"] * entry["price"] for entry in items)
    if total <= 0:
        return None
    parts = []
    for entry in items:
        if entry["need"] > 0:
            parts.append("%s买%s%s" % (entry["noun"], _fmt(entry["need"]), entry["q"]))
        else:
            parts.append("%s不用买" % entry["noun"])
    body = ("扣掉库存，" if deducted else "") + "、".join(parts)
    return "%s，算下来一共要花%s元。" % (body, _fmt(total))


def answer(history, memory=None):
    if not history or len(history) < 2:
        return None
    last = history[-1]
    if not isinstance(last, str):
        return None
    last = last.strip()
    if len(last) < 4 or not _ASK_RE.search(last):
        return None
    if len([str(t) for t in tuple(history)[0::2][:-1]]) < 2:
        return None
    asked_money = bool(_MONEY_ASK_RE.search(last))
    for solver, want_money in ((_solve_rate, False), (_solve_unit_price, True)):
        if want_money and not asked_money:
            continue
        try:
            reply = solver(history)
        except Exception:
            reply = None
        if reply:
            return 1.0, reply
    return None
