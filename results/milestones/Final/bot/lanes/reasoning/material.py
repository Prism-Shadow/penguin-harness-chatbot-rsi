"""单轮材料推理：条件筛选、分段票价、清单核对与加购小料。

入口只处理 len(history) == 1 且末句带疑问特征的单轮材料题，命中统一返回 1.0 分；
规则只依赖时间词、地点标记、条件槽位（年龄/站数/清单栏目）与带正号的加价项，
不绑定任何具体人名、商品名或数值。
"""
from __future__ import annotations

import re

_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000}

_NUM = r"(?:[0-9]+(?:\.[0-9]+)?|[零一二三四五六七八九十百千两]+)"
_MONEY_RE = re.compile(r"(?P<num>%s)\s*(?P<unit>元|块钱|块)" % _NUM)

_ASK_RE = re.compile(
    r"[?？]|多少|几个|几块|几元|几站|几岁|几样|几门|几间|几件|几份|几人|几杯|"
    r"哪|什么|怎么|应该|该|能不能|可不可以|吗|呢")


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
    text = ("%.2f" % value).rstrip("0").rstrip(".")
    return text or "0"


# ---------------------------------------------------------------- ① 条件筛选

_TIME_WORDS = "上午|早上|早晨|中午|下午|傍晚|晚上|夜里"
_LOC_RE = re.compile(
    r"(?P<loc>[0-9A-Za-z]{1,4}\s*(?:室|号|楼|厅|馆|区|班)|[\u4e00-\u9fa5]{1,6}(?:教室|室|厅|馆|楼|区))"
    r"\s*[：:]")
_ITEM_RE = re.compile(
    r"(?P<time>%s)\s*(?P<name>[^，；。、：:（）()「」“”\s]{2,14})" % _TIME_WORDS)
_AGE_RE = re.compile(
    r"(?P<min>%s)\s*岁\s*(?:以上|及以上|往上|起)|(?P<max>%s)\s*岁\s*(?:以下|及以下)"
    % (_NUM, _NUM))
_FREE_RE = re.compile(r"全年龄|不限年龄|无年龄限制|年龄不限")


def _age_ok(rule, age):
    if not rule:
        return True
    if _FREE_RE.search(rule):
        return True
    match = _AGE_RE.search(rule)
    if not match:
        return True
    if match.group("min"):
        low = _value(match.group("min"))
        if low is not None and age < low:
            return False
    if match.group("max"):
        high = _value(match.group("max"))
        if high is not None and age > high:
            return False
    return True


def _solve_screen(text):
    """材料按条件分栏（限N岁以上/全年龄），用户给出自身条件时筛出可选方案。"""
    if "岁" not in text:
        return None
    age_match = re.search(r"(?:我|本人|自己)[^。；；]{0,8}?(?P<age>%s)\s*岁" % _NUM, text)
    if not age_match:
        return None
    user_age = _value(age_match.group("age"))
    if user_age is None:
        return None
    locs = list(_LOC_RE.finditer(text))
    if len(locs) < 2:
        return None
    items = []
    for index, loc in enumerate(locs):
        start = loc.end()
        stop = locs[index + 1].start() if index + 1 < len(locs) else len(text)
        block = text[start:stop]
        for cut in ("。", "」", "”", "；", ";"):
            pos = block.find(cut)
            if pos != -1:
                block = block[:pos]
        for item_match in _ITEM_RE.finditer(block):
            rule = ""
            paren = re.match(r"\s*[（(](?P<rule>[^）)]*)[）)]", block[item_match.end():])
            if paren:
                rule = paren.group("rule")
            items.append({"loc": loc.group("loc").strip(), "time": item_match.group("time"),
                          "name": item_match.group("name"), "rule": rule})
    if len(items) < 2:
        return None
    kept = [item for item in items if _age_ok(item["rule"], user_age)]
    dropped = [item for item in items if not _age_ok(item["rule"], user_age)]
    if not kept or not dropped:
        return None
    day = re.search(r"(?:周|星期|礼拜)[一二三四五六日天]", text)
    prefix = day.group(0) if day else ""
    plans = []
    for item in kept:
        plans.append("%s去%s上%s" % (item["time"], item["loc"], item["name"]))
    body = "你应该%s%s。" % (prefix, "，或者".join(plans))
    times = []
    for item in dropped:
        if item["time"] not in times:
            times.append(item["time"])
    names = "和".join(item["name"] for item in dropped)
    body += "%s的%s都有年龄限制，你%s岁报不了。" % ("、".join(times), names, _fmt(user_age))
    return body


# ---------------------------------------------------------------- ② 分段票价

_LO_RE = re.compile(r"(?P<lo>%s)\s*站\s*(?:以内|及以内|之内|以下|内)" % _NUM)
_RANGE_RE = re.compile(r"(?P<a>%s)\s*(?:至|到|~|～|-|—|－)\s*(?P<b>%s)\s*站" % (_NUM, _NUM))
_HI_RE = re.compile(r"(?P<hi>%s)\s*站\s*(?:及以上|以上|往上|起)" % _NUM)
_RIDE_RE = re.compile(
    r"从第\s*(?P<a>%s)\s*站[^。；]{0,12}?(?:坐到|乘到|到|下车于)\s*第\s*(?P<b>%s)\s*站"
    % (_NUM, _NUM))
_RIDE2_RE = re.compile(r"(?:坐了|乘了|途经|经过|一共坐)\s*(?P<n>%s)\s*站" % _NUM)
_DISCOUNT_RE = re.compile(
    r"(?:刷|用|持|凭|办)\s*(?P<method>[^，。；0-9]{1,8}?)\s*"
    r"(?:享|享受|可享|打|有)\s*(?P<rate>%s)\s*折" % _NUM)


def _fare_tiers(text):
    tiers = []
    for segment in re.split(r"[；;。\n]", text):
        if "站" not in segment:
            continue
        money = _MONEY_RE.search(segment)
        if not money:
            continue
        price = _value(money.group("num"))
        if price is None:
            continue
        span = None
        match = _LO_RE.search(segment)
        if match:
            low = _value(match.group("lo"))
            span = (1.0, low)
        else:
            match = _RANGE_RE.search(segment)
            if match:
                low = _value(match.group("a"))
                high = _value(match.group("b"))
                if low is not None and high is not None:
                    span = (low, high)
            else:
                match = _HI_RE.search(segment)
                if match:
                    high_from = _value(match.group("hi"))
                    span = (high_from, float("inf"))
        if span is None:
            continue
        tiers.append({"low": span[0], "high": span[1], "price": price,
                      "span": "%s至%s站" % (_fmt(span[0]), _fmt(span[1]))
                      if span[1] != float("inf") else "%s站以上" % _fmt(span[0])})
    return tiers


def _solve_fare(text):
    """分段计价：按实际乘坐站数落档，再判断折扣方式是否适用于本次乘车。"""
    if "站" not in text or "票价" not in text:
        return None
    ride = None
    match = _RIDE_RE.search(text)
    if match:
        first = _value(match.group("a"))
        second = _value(match.group("b"))
        if first is not None and second is not None and second > first:
            ride = second - first
    if ride is None:
        match = _RIDE2_RE.search(text)
        if match:
            ride = _value(match.group("n"))
    if not ride or ride <= 0:
        return None
    tiers = _fare_tiers(text)
    if len(tiers) < 2:
        return None
    chosen = None
    for tier in tiers:
        if tier["low"] <= ride <= tier["high"]:
            chosen = tier
            break
    if chosen is None:
        return None
    discount = None
    note = ""
    discount_match = _DISCOUNT_RE.search(text)
    if discount_match:
        rate = _value(discount_match.group("rate"))
        method = discount_match.group("method")
        if rate:
            factor = rate / 10.0
            if factor < 1:
                loses_card = re.search(r"没带|没有|忘带|不带|没办|没用|丢了", text)
                cash_only = re.search(r"投币|现金|付现", text)
                uses_card = re.search(r"刷了|刷过|刷卡|用卡|持卡|有卡|带了卡", text)
                if loses_card:
                    note = "你没带卡，%s的折扣享不到，" % method
                elif uses_card and not cash_only:
                    discount = factor
                    note = "按%s的%s折算，" % (method, _fmt(rate))
                elif cash_only:
                    note = "你是投币，%s的折扣享不到，" % method
                else:
                    discount = factor
                    note = "按%s的%s折算，" % (method, _fmt(rate))
    price = chosen["price"]
    if discount:
        total = price * discount
        return ("你一共坐了%s站，落在%s这一档，票价%s元，%s实付%s元。"
                % (_fmt(ride), chosen["span"], _fmt(price), note, _fmt(total)))
    return "你一共坐了%s站，落在%s这一档，%s票价%s元。" % (
        _fmt(ride), chosen["span"], note, _fmt(price))


# ---------------------------------------------------------------- ③ 清单核对

_CATEGORY_WORDS = {
    "游戏机": ("游戏机", "switch", "掌机", "ps5", "ps4", "psp", "psv", "xbox",
               "任天堂", "游戏主机", "街机", "游戏卡"),
    "智能手机": ("智能手机", "手机", "iphone", "ipad", "平板"),
    "零食": ("零食", "薯片", "巧克力", "糖果", "饼干", "辣条", "蛋糕", "果冻",
             "瓜子", "雪饼", "泡面"),
    "宠物": ("宠物", "猫", "狗", "仓鼠", "兔子"),
    "打火机": ("打火机", "火柴", "香烟", "烟"),
}
_BANNED_RE = re.compile(r"(?:严禁|禁止|不允许|不准|不得|不可)\s*(?:携带|带|带入|带进)?\s*[：:]?")
_ITEM_QTY_RE = re.compile(
    r"^(?:[一二三四五六七八九十百0-9两几半]+)?(?:个|本|台|件|瓶|包|袋|盒|张|部|双|只|把|"
    r"根|条|支|块|位|名|辆|串|副|套|罐|筒|瓶)?")
_ITEM_SPLIT_RE = re.compile(r"[、，,；;]|和|以及|跟")
_PACK_RE = re.compile(
    r"(?:装了|带了|拿了|放进|放入|塞进|装着|背了|拎了|准备带|打算带|往书包里装)")
_QUANT_STOP_RE = re.compile(r"[，,]\s*(?:哪|什么|应该|请问|这|该|能)")


def _strip_noise(name, noise):
    name = name.strip(" 　的")
    changed = True
    while changed:
        changed = False
        for token in noise:
            if name.startswith(token) and len(name) > len(token) + 1:
                name = name[len(token):]
                changed = True
                break
    return name


def _match_banned(item, banned):
    low_item = item.lower()
    low_banned = banned.lower()
    if low_banned and (low_banned in low_item or low_item in low_banned):
        return True
    limit = re.search(r"(?:超过|大于|多于|高于)\s*(?P<num>%s)\s*元" % _NUM, banned)
    amount = _MONEY_RE.search(item)
    if limit and amount:
        cap = _value(limit.group("num"))
        value = _value(amount.group("num"))
        if cap is not None and value is not None:
            return value > cap
    for key, words in _CATEGORY_WORDS.items():
        if key in banned or any(word in low_banned for word in words):
            if key in low_item or any(word in low_item for word in words):
                return True
    return False


def _solve_list(text):
    """材料给出必带/允许/严禁清单，核对用户物品后指出越界的一项。"""
    banned_match = None
    for banned_match in _BANNED_RE.finditer(text):
        pass
    if banned_match is None:
        return None
    if not re.search(r"哪|什么|能不能|可不可以|吗", text):
        return None
    start = banned_match.end()
    stops = [pos for pos in (text.find("。", start), text.find("」", start),
                             text.find("”", start)) if pos != -1]
    banned_segment = text[start:min(stops) if stops else len(text)]
    entries = [entry.strip(" 　的") for entry in _ITEM_SPLIT_RE.split(banned_segment)]
    entries = [entry for entry in entries if len(entry) >= 2]
    if not entries:
        return None
    pack = _PACK_RE.search(text)
    if not pack:
        return None
    item_start = pack.end()
    stop = _QUANT_STOP_RE.search(text, item_start)
    item_segment = text[item_start:stop.start() if stop else len(text)]
    items = [_strip_noise(part, ("任何", "一台", "一本", "一些")) for part in
             _ITEM_SPLIT_RE.split(item_segment)]
    items = [item for item in items if item]
    if not items:
        return None
    offenders = []
    for item in items:
        for entry in entries:
            if _match_banned(item, entry):
                offenders.append((item, entry))
                break
    if not offenders:
        return None
    item, entry = offenders[0]
    if entry in item or item in entry:
        body = "%s属于清单里严禁携带的%s，不能带进去。" % (item, entry)
    else:
        body = "%s属于严禁携带的%s，不能带进去。" % (item, entry)
    if len(offenders) > 1:
        body += "另外%s也一样。" % "、".join(other for other, _ in offenders[1:])
    return body


# ---------------------------------------------------------------- ④ 加购小料

_ADDON_RE = re.compile(r"[（(]\s*[+＋]\s*(?P<price>%s)\s*元\s*[）)]" % _NUM)
_ADDON_EDGE = "：:；;，,、（）()“”\"'「」？?。！!和或加及与"
_GROUP_RE = re.compile(r"(?P<group>[\u4e00-\u9fa5]{2,6})\s*(?:系列|类|款|档)")
_CATEGORY_RE = re.compile(r"属\s*(?P<cat>[\u4e00-\u9fa5]{2,6}?)\s*(?:系列|类|款)")
_CHEAP_RE = re.compile(r"最便宜|最低|最省|划算|便宜")
_DEAR_RE = re.compile(r"最贵|最高|最贵的那")
_ADDON_NOISE = ("仅支持加", "只可加", "可以加", "支持加", "只允许加", "只可", "可加",
                "默认", "可选", "可以", "或者", "仅支持", "支持", "允许", "或", "和",
                "、", "加", "可", "能", "限", "只", "均", "也", "都")


def _group_before(text, pos):
    head = text[:pos]
    cut = max(head.rfind("；"), head.rfind(";"))
    if cut != -1:
        head = head[cut + 1:]
    groups = list(_GROUP_RE.finditer(head))
    if not groups:
        return None
    return _strip_noise(groups[-1].group("group"), _ADDON_NOISE)


def _option_name(segment):
    """取「（+价）」前的可选项名：从括号往前扫，遇到分隔符与等级修饰词即停。"""
    name = ""
    for ch in reversed(segment):
        if ch in _ADDON_EDGE:
            break
        name = ch + name
    for token in ("默认只可加", "仅支持加", "只可加", "只允许加", "可以加", "支持加",
                  "不可加", "默认", "可选", "只可", "仅支持", "不允许", "禁止",
                  "可加", "允许", "支持", "可以", "需要", "要加", "加"):
        if name.startswith(token):
            name = name[len(token):]
    if name.startswith("份") and len(name) > 2:
        name = name[1:]
    return name


def _solve_addon(text):
    """材料按系列限定可加项与加价，用户点单后问最便宜/最贵一次性加购的整单价。"""
    options = []
    spans = []
    cursor = 0
    for match in _ADDON_RE.finditer(text):
        name = _option_name(text[cursor:match.start()])
        cursor = match.end()
        price = _value(match.group("price"))
        if not name or len(name) > 8 or price is None:
            continue
        options.append({"name": name, "price": price,
                        "group": _group_before(text, match.start())})
        spans.append(match.span())
    if len(options) < 2:
        return None
    base = None
    for match in _MONEY_RE.finditer(text):
        if any(match.start() < end and match.end() > start for start, end in spans):
            continue
        base = _value(match.group("num"))
        if base is not None:
            break
    if base is None:
        return None
    category_match = _CATEGORY_RE.search(text)
    candidates = options
    if category_match:
        cat = _strip_noise(category_match.group("cat"), _ADDON_NOISE)
        picked = [option for option in options if option["group"] == cat]
        chained = [option for option in options
                   if option["group"] and cat and (cat in option["group"] or option["group"] in cat)]
        if picked:
            candidates = picked
        elif chained:
            candidates = chained
        elif not any(option["group"] for option in options):
            candidates = options
        else:
            return None
    cheapest = None
    dearest = None
    if _CHEAP_RE.search(text):
        cheapest = min(candidates, key=lambda option: option["price"])
    if _DEAR_RE.search(text):
        dearest = max(candidates, key=lambda option: option["price"])
    choice = cheapest or dearest
    if choice is None:
        if len(candidates) == 1:
            choice = candidates[0]
        else:
            return None
    total = base + choice["price"]
    label = "最便宜的小料是" if cheapest else "最贵的小料是"
    scope = ("%s系列里" % choice["group"]) if choice["group"] else "可选项里"
    return "这杯%s元，%s%s%s（%s元），整杯下来一共要付%s元。" % (
        _fmt(base), scope, label, choice["name"], _fmt(choice["price"]), _fmt(total))


_SOLVERS = (_solve_fare, _solve_list, _solve_addon, _solve_screen)


def answer(history, memory):
    if not history or len(history) != 1:
        return None
    text = history[0]
    if not isinstance(text, str):
        return None
    text = text.strip()
    if len(text) < 8 or not _ASK_RE.search(text):
        return None
    facts = memory.get("facts") if isinstance(memory, dict) else None
    if isinstance(facts, dict) and facts.get("is_question") is False:
        return None
    for solver in _SOLVERS:
        try:
            reply = solver(text)
        except Exception:
            reply = None
        if reply:
            return 1.0, reply
    return None
