"""多轮合并补充算子：① 跨用户轮时长累加；② 「原价小计 − 优惠 − 票据抵扣」差额核算。

入口只处理 len(history) >= 2 且末轮是明确提问句的情形，命中统一 1.0 分。
数值只取自用户轮 history[0::2] 的陈述部分（末轮提问轮除外），助手回复里的数字不参与。
规则依赖计量单位、抵扣率槽位、限额/取消限额词与优惠动词，不绑定具体物品名或题面数值。
"""
from __future__ import annotations

import re

_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000}

_NUM = r"(?:[0-9]+(?:\.[0-9]+)?|[零一二三四五六七八九十百千两]+)"
_COUNT_UNIT = r"张|个|件|份|杯|盒|瓶|颗|枚|套|袋|条|只|本|支|块"

_ASK_RE = re.compile(r"[?？]|多少|几|一共|总共|合计|加起来|合起来|总价|还得|还要|再掏|补多少")

_FIX_RE = re.compile(r"其实|改成|改为|更正|应该是|算错|说错|重新量|重新算")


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


def _prior_user_turns(history):
    turns = [str(t) for t in tuple(history or ())[0::2]]
    return turns[:-1]


def _overlaps(span, spans):
    lo, hi = span
    return any(lo < other_hi and other_lo < hi for other_lo, other_hi in spans)


# ---------------------------------------------------------------- ① 时长累加

_TIME_RE = re.compile(r"(?P<num>%s)\s*(?P<unit>小时|钟头|分钟)" % _NUM)
_TIME_SCALE = {"小时": 60.0, "钟头": 60.0, "分钟": 1.0}


def _solve_time(history, last):
    if not re.search(r"分钟|小时|多久|时长|多少时间|耗时", last):
        return None
    if not re.search(r"多少|几|一共|总共|合计|加起来|全程|总", last):
        return None
    entries = []
    for turn in _prior_user_turns(history):
        for match in _TIME_RE.finditer(turn):
            value = _value(match.group("num"))
            if value is None:
                continue
            minutes = value * _TIME_SCALE[match.group("unit")]
            if _FIX_RE.search(turn) and entries:
                entries[-1] = minutes
            else:
                entries.append(minutes)
    if len(entries) < 3:
        return None
    total = sum(entries)
    if total <= 0:
        return None
    ask_hour = bool(re.search(r"小时", last)) and not re.search(r"分钟", last)
    if ask_hour:
        amount, unit = total / 60.0, "小时"
    else:
        if total % 60 == 0 and re.search(r"小时", last) and not re.search(r"分钟", last):
            amount, unit = total / 60.0, "小时"
        else:
            amount, unit = total, "分钟"
    return "把这几段全加起来，全程一共是%s%s。" % (_fmt(amount), unit)


# ---------------------------------------------------------------- ② 原价 − 优惠 − 抵扣

_RATE_RE = re.compile(
    r"每\s*(?P<q>%s)\s*[^。；;，,0-9]{0,16}?(?:顶|抵|换|当|值|算)\s*"
    r"(?P<val>%s)\s*(?:元|块钱|块)" % (_COUNT_UNIT, _NUM))
_DISC_RE = re.compile(
    r"(?:再减|立减|减|优惠|便宜|省|折扣|减免)\s*(?:掉|去|了)?\s*"
    r"(?P<val>%s)\s*(?:元|块钱|块)" % _NUM)
_DISC_REV_RE = re.compile(
    r"(?P<val>%s)\s*(?:元|块钱|块)\s*(?:的)?\s*(?:优惠|折扣|减免)" % _NUM)
_MONEY_RE = re.compile(r"(?P<val>%s)\s*(?:元|块钱|块)" % _NUM)
_CAP_RE = re.compile(
    r"(?:限用|限购|上限|限额|最多|仅限|限)\s*(?P<num>%s)\s*(?:%s)"
    % (_NUM, _COUNT_UNIT))
_NOCAP_RE = re.compile(r"不限|不设限|全用|都用|全部用上|都能用|没有?上限|取消.{0,8}限")
_MONEY_ASK_RE = re.compile(r"元|块钱|块|钱|掏|付|花|补|差价")


def _solve_voucher(history, last):
    if not _MONEY_ASK_RE.search(last):
        return None
    rate_value = None
    rate_unit = None
    prices = []
    discounts = []
    cap = None
    quantity = None
    for turn in _prior_user_turns(history):
        rate_spans = []
        for match in _RATE_RE.finditer(turn):
            value = _value(match.group("val"))
            if not value or value <= 0:
                continue
            if rate_value is None:
                rate_value = value
                rate_unit = match.group("q")
            rate_spans.append(match.span())
        disc_spans = []
        for pattern in (_DISC_RE, _DISC_REV_RE):
            for match in pattern.finditer(turn):
                if _overlaps(match.span(), rate_spans):
                    continue
                value = _value(match.group("val"))
                if value is None or value <= 0:
                    continue
                disc_spans.append(match.span())
                discounts.append(value)
        for match in _MONEY_RE.finditer(turn):
            if _overlaps(match.span(), rate_spans) or _overlaps(match.span(), disc_spans):
                continue
            value = _value(match.group("val"))
            if value is None or value <= 0:
                continue
            prices.append(value)
        caps = []
        for match in _CAP_RE.finditer(turn):
            value = _value(match.group("num"))
            if value and value > 0:
                caps.append((match.span(), value))
        if _NOCAP_RE.search(turn):
            cap = None
        elif caps:
            cap = caps[-1][1]
        if rate_unit:
            spans = [span for span, _ in caps]
            for match in re.finditer(r"(?P<num>%s)\s*%s" % (_NUM, re.escape(rate_unit)), turn):
                if _overlaps(match.span(), spans):
                    continue
                head = turn[max(0, match.start() - 6):match.start()]
                if re.search(r"限|最多|上限|前|原本", head):
                    continue
                value = _value(match.group("num"))
                if value is not None and value >= 0:
                    quantity = value
    if rate_value is None or rate_unit is None:
        return None
    if len(prices) < 2 or quantity is None:
        return None
    used = quantity if cap is None or quantity <= cap else cap
    total = sum(prices) - sum(discounts) - used * rate_value
    if total <= 0:
        return None
    parts = ["这几样一共%s元" % _fmt(sum(prices))]
    if discounts:
        parts.append("减掉%s元优惠" % _fmt(sum(discounts)))
    if used * rate_value > 0:
        parts.append("%s%s%s抵掉%s元" % (_fmt(used), rate_unit, "",
                                       _fmt(used * rate_value)))
    return "，".join(parts) + "，最后还得再掏%s元。" % _fmt(total)


def answer(history, memory=None):
    if not history or len(history) < 2:
        return None
    last = history[-1]
    if not isinstance(last, str):
        return None
    last = last.strip()
    if len(last) < 4 or not _ASK_RE.search(last):
        return None
    if len(_prior_user_turns(history)) < 2:
        return None
    for solver in (_solve_time, _solve_voucher):
        try:
            reply = solver(history, last)
        except Exception:
            reply = None
        if reply:
            return 1.0, reply
    return None
