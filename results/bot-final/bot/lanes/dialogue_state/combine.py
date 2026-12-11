"""多轮合并计算：表盘读数差值、个人账目加减、均摊费用与后轮纠偏覆盖。

只遍历用户轮（history[0::2][:-1]）取数，末轮只用于判断提问与汇总意图。
"""
from __future__ import annotations

import re

_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(元|块钱|块|吨|度|升|公斤|斤|公里|千米|千瓦时)")
_MONEY = ("元", "块钱", "块")
_USAGE_RE = re.compile(r"用了|用量|实际用|消耗|耗费|走了|跑了")
_READING_RE = re.compile(r"读数|表盘|码表|表上|抄表|停在|显示|走字|里程|电表|水表")
_FEE_RE = re.compile(r"配送|送餐|外送|包装|服务费|运费|跑腿|上门|平台收")
_CUT_RE = re.compile(r"退|减|优惠|折扣|便宜|省|抵扣|返|少收|下调|补贴")
_REVISE_RE = re.compile(r"记错|说错|改口|更正|应该是|其实是|改成|改为|调成|不是.{0,12}?(?:是|而是)")
_SPLIT_RE = re.compile(r"平摊|均摊|分摊|对半|一人一半|AA|各付|人均|各出")
_ASK_RE = re.compile(r"[?？]|多少|几|一共|总共|合计|合起来|加起来|算上|总价|总和")
_SELECT_RE = re.compile(r"哪个|哪一|哪家|哪种|还是|备选|方案|第二个|第三个|换一个|改成")
_SUM_RE = re.compile(r"合起来|一共|总共|合计|加起来|两个月|这俩月|总和|总计|两个")
_PLACE_Q_RE = re.compile(r"押金|在哪儿|在哪儿|在哪|哪里|哪儿|哪个摊位|地点|位置|怎么走|去哪儿")
_COST_SUM_RE = re.compile(r"一共|总共|合计|加起来|总和|总计|总价|总花|总费用|总账|多少")


def _fmt(value):
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return ("%.2f" % value).rstrip("0").rstrip(".")


def _persons(text):
    for pattern, extra in (
        (r"另外\s*(\d+)\s*个", 1),
        (r"和\s*(\d+)\s*个?(?:同事|朋友|同学|室友|同伴)", 1),
        (r"我们\s*(\d+)\s*个?人", 0),
        (r"(\d+)\s*个人", 0),
    ):
        found = re.search(pattern, text)
        if found:
            return int(found.group(1)) + extra
    if re.search(r"我们俩|两个人|2个人|对半|一人一半|AA", text):
        return 2
    if re.search(r"仨|三个人", text):
        return 3
    return 2


def _parse(prior):
    readings, usages, items, fees = [], [], [], []

    def classify(turn, match):
        value = float(match.group(1))
        unit = match.group(2)
        if unit in _MONEY:
            before = turn[max(0, match.start() - 16):match.start()]
            after = turn[match.end():match.end() + 14]
            if _FEE_RE.search(before + after) and not _CUT_RE.search(before):
                fees.append(value)
            elif _CUT_RE.search(before):
                items.append(-value)
            else:
                items.append(value)
            return
        before = turn[max(0, match.start() - 16):match.start()]
        after = turn[match.end():match.end() + 12]
        if _USAGE_RE.search(before):
            usages.append((value, unit))
        elif _READING_RE.search(before[-10:]) or _READING_RE.search(after):
            readings.append((value, unit))
        else:
            usages.append((value, unit))

    for turn in prior:
        matches = list(_NUM_RE.finditer(turn))
        if not matches:
            continue
        if _REVISE_RE.search(turn):
            money = [m for m in matches if m.group(2) in _MONEY]
            others = [m for m in matches if m.group(2) not in _MONEY]
            if money:
                newest = float(money[-1].group(1))
                if _CUT_RE.search(turn[max(0, money[-1].start() - 16):money[-1].start()]):
                    newest = -newest
                if items:
                    items[-1] = newest
                else:
                    items.append(newest)
            for match in others:
                value = float(match.group(1))
                before = turn[max(0, match.start() - 16):match.start()]
                if _USAGE_RE.search(before) and usages:
                    usages[-1] = (value, match.group(2))
                elif readings:
                    readings[-1] = (value, match.group(2))
                elif _USAGE_RE.search(before):
                    usages.append((value, match.group(2)))
                else:
                    readings.append((value, match.group(2)))
            continue
        for match in matches:
            classify(turn, match)
    return readings, usages, items, fees


def answer(history, memory=None):
    if history is None or len(history) < 2:
        return None
    turns = [str(turn) for turn in history]
    last = turns[-1]
    if not last or not _ASK_RE.search(last):
        return None
    if _REVISE_RE.search(last) or _SELECT_RE.search(last):
        return None
    users = turns[0::2]
    prior = users[:-1]
    if not prior:
        return None
    readings, usages, items, fees = _parse(prior)
    asks_sum = bool(_SUM_RE.search(last))

    if len(readings) >= 2:
        delta = readings[-1][0] - readings[-2][0]
        if delta > 0:
            unit = usages[-1][1] if usages else readings[-1][1]
            if asks_sum and usages:
                total = delta + sum(value for value, _ in usages)
                return 1.0, "这两个月合起来你一共用了%s%s。" % (_fmt(total), unit)
            if not asks_sum:
                return 1.0, "这一段时间你一共用了%s%s。" % (_fmt(delta), unit)
            return 1.0, "这两个月合起来你一共用了%s%s。" % (_fmt(delta), unit)

    if _PLACE_Q_RE.search(last) or not _COST_SUM_RE.search(last):
        # 问的是地点/押金/单价或多笔的"总共"，先让路给指代消解与多轮合并席位，
        # 避免把各条目金额直接相加。
        return None
    if not items and not fees:
        return None

    total = sum(items)
    if fees:
        amount = sum(fees)
        if _SPLIT_RE.search("".join(users)):
            people = _persons("".join(users))
            if people >= 2:
                amount = amount / people
        total += amount
    if total <= 0:
        return None
    return 1.0, "算下来你这边总共%s元。" % _fmt(total)
