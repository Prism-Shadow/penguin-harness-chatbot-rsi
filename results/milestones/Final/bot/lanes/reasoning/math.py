"""单轮材料与算式推理（math）：量词配对、单价×数量、折扣倍率、均摊与到点时间。

入口只处理 len(history) == 1 且末句带疑问特征的单轮材料题，命中统一给 1.0 分。
所有规则只依赖量词、单价词、时间词、人数词等句法槽位，不绑定具体人名或数值。
"""
from __future__ import annotations

import re

_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000}

_QUANTS = ("平方米", "立方米", "厘米", "毫米", "毫升", "公斤", "千克", "公里",
           "千米", "分钟", "小时", "钟头", "亩", "张", "份", "碗", "根", "件",
           "本", "瓶", "支", "包", "只", "套", "次", "斤", "升", "克", "米",
           "度", "吨", "杯", "盒", "箱", "条", "袋", "罐", "筐", "把", "双",
           "对", "间", "人", "天", "页", "层", "桌", "片", "场", "段", "趟",
           "遍", "台", "辆", "棵", "颗", "粒", "枚", "个")

_NUM_TOKEN = r"(?:[0-9]+(?:\.[0-9]+)?|[零一二三四五六七八九十百千两]+)"
_QUANT_ALT = "|".join(sorted(
    set(_QUANTS) | {"张纸", "张", "页纸", "碗", "根", "瓶", "份", "本", "个"},
    key=len, reverse=True))

_NUM_QUANT_RE = re.compile(r"(?P<num>%s)\s*(?P<quant>%s)" % (_NUM_TOKEN, _QUANT_ALT))
_BARE_QUANT_RE = re.compile(r"(?:每|一)\s*(?P<quant>%s)" % _QUANT_ALT)
_MONEY_RE = re.compile(
    r"(?P<num>%s)\s*(?P<unit>块钱|块|元|毛钱|毛|角钱|角)"
    r"(?:\s*(?P<jiao>[0-9])(?![0-9十百千]))?" % _NUM_TOKEN)
_CLOCK_RE = re.compile(
    r"(?P<period>上午|早上|早晨|中午|下午|傍晚|晚上|夜里)?\s*"
    r"(?P<hour>%s)\s*[点时]\s*(?P<minute>%s)?\s*分?" % (_NUM_TOKEN, _NUM_TOKEN))
_SPEED_A = re.compile(
    r"每\s*个?\s*(?P<time>分钟|分|小时|钟头)\s*(?P<val>%s)\s*(?P<dist>米|公里|千米)"
    % _NUM_TOKEN)
_SPEED_B = re.compile(
    r"(?P<val>%s)\s*(?P<dist>米|公里|千米)\s*(?:每|一)\s*个?\s*(?P<time>分钟|分|小时|钟头)"
    % _NUM_TOKEN)
_SPEED_C = re.compile(
    r"(?:时速|速度|车速)\s*(?:大概|大约|约|差不多|是|为)?\s*(?P<val>%s)\s*(?P<dist>公里|千米|米)"
    % _NUM_TOKEN)
_DURATION_RE = re.compile(r"(?P<val>%s)\s*个?\s*(?P<unit>分钟|小时|钟头)" % _NUM_TOKEN)
_DIST_RE = re.compile(r"(?P<val>%s)\s*(?P<unit>公里|千米|米)" % _NUM_TOKEN)
_FOLD_RE = re.compile(
    r"(?:打|按|给)?\s*(?P<val>[0-9]+(?:\.[0-9]+)?|[一二三四五六七八九])\s*折")
_PERCENT_RE = re.compile(
    r"(?P<val>[0-9]+(?:\.[0-9]+)?)\s*[%％]|百分之(?P<cn>[零一二三四五六七八九十百]+)")
_MULTIPLE_RE = re.compile(r"(?P<val>%s)\s*倍" % _NUM_TOKEN)
_FULLCUT_RE = re.compile(
    r"满\s*(?P<th>%s)\s*[^0-9]{0,4}?减\s*(?P<cut>%s)" % (_NUM_TOKEN, _NUM_TOKEN))

_QUESTION_RE = re.compile(
    r"[?？]|[吗呢]\s*[。！!]*$|多少|几点|几时|什么时候|何时|多久|多长时间|"
    r"总共|合计|总价|平均|人均|一共|该付|得付|该转|该出|能到|还剩|剩下|"
    r"能装|几瓶|几袋|几盒|几桶|几份|几个|几斤|几吨|几公里|几小时|几分钟|"
    r"够不够|差多少|多多少|少多少")
_SPLIT_RE = re.compile(r"平均|每人|每个人|平摊|均摊|分摊|人均|各付|各自|一人一半|AA")


def _cn_to_int(text):
    if not text:
        return None
    if re.fullmatch(r"[0-9]+", text):
        return int(text)
    total = 0
    current = 0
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


def _money_value(match):
    value = _value(match.group("num"))
    if value is None:
        return 0.0
    if match.group("unit") in ("毛", "毛钱", "角", "角钱"):
        return value / 10.0
    # “1块5”“7元5”这类口语小数：整元后紧跟的单个数字是角。
    jiao = match.group("jiao") if "jiao" in match.re.groupindex else None
    if jiao and match.group("unit") in ("块", "块钱", "元"):
        return value + int(jiao) / 10.0
    return value


def _overlaps(span, spans):
    for start, end in spans:
        if span[0] < end and span[1] > start:
            return True
    return False


def _speed(text):
    """返回 (每分钟米数, 匹配区间列表)。"""
    spans = []
    speed = None
    for match in _SPEED_A.finditer(text):
        spans.append(match.span())
        value = _value(match.group("val"))
        if value:
            speed = (value * 1000.0 if match.group("dist") in ("公里", "千米") else value)
            speed /= (value * 0 + 60.0 if match.group("time") in ("小时", "钟头") else 1.0)
    for match in _SPEED_B.finditer(text):
        spans.append(match.span())
        value = _value(match.group("val"))
        if value:
            dist = value * 1000.0 if match.group("dist") in ("公里", "千米") else value
            speed = dist / (60.0 if match.group("time") in ("小时", "钟头") else 1.0)
    for match in _SPEED_C.finditer(text):
        spans.append(match.span())
        value = _value(match.group("val"))
        if value:
            if match.group("dist") in ("公里", "千米"):
                speed = value * 1000.0 / 60.0
            else:
                speed = value
    return speed, spans


def _distances(text, excluded):
    result = []
    for match in _DIST_RE.finditer(text):
        if _overlaps(match.span(), excluded):
            continue
        tail = text[match.end():match.end() + 1]
        if tail == "每":
            continue
        head = text[max(0, match.start() - 2):match.start()]
        if "每" in head or head.endswith("分") or head.endswith("钟"):
            continue
        value = _value(match.group("val"))
        if value is None:
            continue
        result.append(value * 1000.0 if match.group("unit") in ("公里", "千米") else value)
    return result


def _durations(text, excluded):
    result = []
    for match in _DURATION_RE.finditer(text):
        if _overlaps(match.span(), excluded):
            continue
        value = _value(match.group("val"))
        if value is None:
            continue
        result.append(value * 60.0 if match.group("unit") in ("小时", "钟头") else value)
    return result


def _clock_text(minutes):
    minutes = int(round(minutes)) % (24 * 60)
    hour, minute = divmod(minutes, 60)
    if hour < 12:
        period = "上午"
    elif hour == 12:
        period = "中午"
    else:
        period = "下午"
    hour12 = hour if 1 <= hour <= 12 else (hour - 12 if hour > 12 else 12)
    if minute:
        return "%s%d点%02d分（%d:%02d）" % (period, hour12, minute, hour, minute)
    return "%s%d点（%d:00）" % (period, hour12, hour)


def _solve_clock(text):
    match = _CLOCK_RE.search(text)
    if not match:
        return None
    wants_arrival = bool(re.search(r"几点|几时|什么时候|何时|能到|到达|赶到", text))
    wants_duration = bool(re.search(r"多久|多长时间|多少分钟|多少小时|几分钟|几个小时|要多久", text))
    if not (wants_arrival or wants_duration):
        return None
    hour = _value(match.group("hour"))
    minute = _value(match.group("minute")) if match.group("minute") else 0.0
    if hour is None or hour > 24 or minute is None or minute >= 60:
        return None
    period = match.group("period") or ""
    if period in ("下午", "傍晚", "晚上", "夜里") and hour < 12:
        hour += 12
    elif period == "中午" and hour < 11:
        hour += 12
    start = hour * 60 + minute

    speed, speed_spans = _speed(text)
    excluded = speed_spans + [match.span()]
    dists = _distances(text, excluded)
    durs = _durations(text, excluded)

    total = 0.0
    pieces = []
    travel = None
    if speed and dists:
        travel = sum(dists) / speed
        total += travel
        pieces.append("路上要%s分钟" % _fmt(travel))
    for item in durs:
        if travel is not None and abs(item - travel) < 0.6:
            continue
        total += item
        pieces.append("再多花%s分钟" % _fmt(item))
    if total <= 0:
        return None
    pieces.append("共%s分钟" % _fmt(total))
    body = "，".join(pieces)
    if wants_duration and not wants_arrival:
        return "%s。" % body
    return "%s，%s能到。" % (body, _clock_text(start + total))


def _signed_amount(text, match):
    value = _money_value(match)
    head = text[max(0, match.start() - 10):match.start()]
    if re.search(r"减|优惠|便宜|省|退|返|扣|少收|免", head):
        return -value
    return value


def _find_count(text, quant, price_span):
    candidates = []
    for match in _NUM_QUANT_RE.finditer(text):
        if match.group("quant") != quant:
            continue
        value = _value(match.group("num"))
        if value is None or value <= 0:
            continue
        start, end = match.span()
        if start < price_span[1] and end > price_span[0]:
            continue
        if value == 1 and 0 <= start - price_span[1] <= 3:
            # “一元一根”里的计量标记，不是数量
            continue
        if start >= price_span[1]:
            candidates.append(((0, start - price_span[1]), value))
        else:
            candidates.append(((1, price_span[0] - end), value))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0][0], item[0][1]))
    return candidates[0][1]


def _unit_prices(text, hits):
    units = []
    used = set()
    for index, match in enumerate(hits):
        quant = None
        after = text[match.end():match.end() + 8]
        anchor = re.match(r"\s*一?\s*(%s)" % _QUANT_ALT, after)
        if anchor:
            quant = anchor.group(1)
        window = text[max(0, match.start() - 12):match.start()]
        if "每" in window:
            quants = [item.group("quant") for item in _NUM_QUANT_RE.finditer(window)]
            quants += [item.group(0) for item in _BARE_QUANT_RE.finditer(window)]
            if quants:
                quant = max(quants, key=len)
        if quant:
            units.append((_money_value(match), quant, match.span()))
            used.add(index)
    return units, used


def _solve_unit_price(text):
    hits = list(_MONEY_RE.finditer(text))
    if not hits:
        return None
    units, used = _unit_prices(text, hits)
    if not units:
        return None
    total = 0.0
    counted = 0
    for price, quant, span in units:
        count = _find_count(text, quant, span)
        if count is None:
            continue
        total += price * count
        counted += 1
    if not counted:
        return None
    extras = 0.0
    for index, match in enumerate(hits):
        if index in used:
            continue
        extras += _signed_amount(text, match)
    grand = total + extras
    if abs(grand) < 1e-9:
        return None
    if extras > 1e-9:
        return "按单价乘数量算下来%s元，再加上%s元其他费用，一共%s元。" % (
            _fmt(total), _fmt(extras), _fmt(grand))
    if extras < -1e-9:
        return "按单价乘数量算下来%s元，再减去%s元，一共%s元。" % (
            _fmt(total), _fmt(-extras), _fmt(grand))
    return "按单价和数量算下来，一共%s元。" % _fmt(grand)


def _solve_discount(text):
    hits = list(_MONEY_RE.finditer(text))
    if not hits:
        return None
    factor = None
    position = None
    fold = _FOLD_RE.search(text)
    if fold:
        value = _value(fold.group("val"))
        if value:
            factor = value / 10.0 if value > 1 else value
            position = fold.start()
    if factor is None:
        percent = _PERCENT_RE.search(text)
        if percent:
            raw = percent.group("val")
            value = _value(raw) if raw else _value(percent.group("cn"))
            if value:
                factor = value / 100.0
                position = percent.start()
    if factor is None:
        fullcut = _FULLCUT_RE.search(text)
        if not fullcut:
            return None
        threshold = _value(fullcut.group("th"))
        cut = _value(fullcut.group("cut"))
        if not threshold or not cut:
            return None
        total = sum(_signed_amount(text, match) for match in hits)
        if total < threshold:
            return "总共%s元，没到满%s元，付%s元。" % (_fmt(total), _fmt(threshold), _fmt(total))
        return "总共%s元，满%s元减%s元，实付%s元。" % (
            _fmt(total), _fmt(threshold), _fmt(cut), _fmt(total - cut))
    base_index = None
    if position is not None:
        for index, match in enumerate(hits):
            if match.start() < position:
                base_index = index
    if base_index is None:
        base_index = 0
    base = _money_value(hits[base_index])
    price = base * factor
    adjust = 0.0
    for index, match in enumerate(hits):
        if index == base_index:
            continue
        adjust += _signed_amount(text, match)
    total = price + adjust
    if abs(total) < 1e-9:
        return None
    body = "原价%s元按%s算下来是%s元" % (_fmt(base), _fmt(factor), _fmt(price))
    if adjust > 1e-9:
        body += "，再加%s元" % _fmt(adjust)
    elif adjust < -1e-9:
        body += "，再减%s元" % _fmt(-adjust)
    return "%s，一共%s元。" % (body, _fmt(total))


def _solve_multiple(text):
    multiple = _MULTIPLE_RE.search(text)
    if not multiple:
        return None
    factor = _value(multiple.group("val"))
    if not factor or factor <= 0:
        return None
    hits = list(_MONEY_RE.finditer(text))
    if not hits:
        return None
    base_match = None
    base = None
    for match in hits:
        window = text[max(0, match.start() - 6):match.start()]
        if "每" in window:
            base_match = match
            base = _money_value(match)
            break
    if base is None:
        base_match = hits[0]
        base = _money_value(hits[0])
    count = None
    for match in _NUM_QUANT_RE.finditer(text):
        if match.group("quant") not in ("小时", "分钟", "个", "件", "份", "天", "次"):
            continue
        value = _value(match.group("num"))
        if value and value > 1:
            count = value
    total = base * factor
    if count:
        total *= count
    return "按%s倍算，%s元乘以%s%s，一共%s元。" % (
        _fmt(factor), _fmt(base), _fmt(factor),
        ("再乘以" + _fmt(count) if count else ""), _fmt(total))


def _solve_tier(text):
    first = re.search(r"(?P<val>%s)\s*(?P<unit>%s)\s*(?:以内|以下|之内|内|不超过)"
                      % (_NUM_TOKEN, _QUANT_ALT), text)
    if not first:
        return None
    unit = first.group("unit")
    threshold = _value(first.group("val"))
    if not threshold:
        return None
    over = re.search(r"超过|超出|以上|超出部分|超出的部分", text)
    if not over:
        return None
    price_re = re.compile(r"每\s*%s[^，。；0-9]{0,6}?([0-9]+(?:\.[0-9]+)?)\s*元" % re.escape(unit))
    prices = [(match.start(), float(match.group(1))) for match in price_re.finditer(text)]
    low = [item for item in prices if item[0] < over.start()]
    high = [item for item in prices if item[0] > over.start()]
    if not low or not high:
        return None
    usage = None
    for match in re.finditer(r"(%s)\s*%s" % (_NUM_TOKEN, re.escape(unit)), text):
        value = _value(match.group(1))
        if value is None or abs(value - threshold) < 1e-9:
            continue
        usage = value
    if not usage:
        return None
    low_price = low[-1][1]
    high_price = high[0][1]
    total = min(usage, threshold) * low_price + max(usage - threshold, 0.0) * high_price
    return "%s%s按%s元算，超出部分%s%s按%s元算，一共%s元。" % (
        _fmt(min(usage, threshold)), unit, _fmt(low_price),
        _fmt(max(usage - threshold, 0.0)), unit, _fmt(high_price), _fmt(total))


_MASS_ALT = "升|毫升|公斤|千克|斤|克|吨|个|块"


def _to_base(value, unit):
    """把带单位的量换算到同类基准（克/毫升/个），返回 (基准值, 量纲, 换算系数)。"""
    conv = _CONVERSIONS.get(unit)
    if conv is None:
        return None, None, None
    return value * conv[1], conv[0], conv[1]


def _answer_quant(text):
    """问题里「多少/几 + 量词」的量词，即答案该用的计数单位。"""
    for match in re.finditer(r"(?:多少|几)\s*(?P<q>%s)" % _QUANT_ALT, text):
        return match.group("q")
    return None


def _solve_container(text):
    if not re.search(r"装|分装|盛|灌", text):
        return None
    per = re.search(
        r"每\s*(?P<q>个|瓶|袋|盒|箱|桶|罐|份|筒|包)?\s*(?:能|可以|可)?\s*装\s*"
        r"(?P<val>%s)\s*(?P<unit>%s)?" % (_NUM_TOKEN, _MASS_ALT), text)
    if not per:
        return None
    unit = per.group("unit")
    each = _value(per.group("val"))
    if not each:
        return None
    each_base, dim, _ = _to_base(each, unit) if unit else (each, "count", 1.0)
    if each_base is None:
        return None
    total = None
    total_unit = unit
    for match in re.finditer(r"(%s)\s*(%s)" % (_NUM_TOKEN, _MASS_ALT), text):
        if match.start() >= per.start():
            continue
        value = _value(match.group(1))
        base, other_dim, _ = _to_base(value, match.group(2))
        if value is None or base is None or other_dim != dim:
            continue
        if abs(base - each_base) < 1e-9:
            continue
        total = base
        total_unit = match.group(2)
    if not total:
        return None
    count = int(total // each_base)
    rest_base = total - count * each_base
    quant = _answer_quant(text) or per.group("q") or "份"
    scale = _CONVERSIONS.get(total_unit, ("", 1.0))[1]
    shown_total = ("%s%s" % (_fmt(total / scale), total_unit)) if total_unit else _fmt(total)
    shown_each = ("%s%s" % (_fmt(each), unit)) if unit else _fmt(each)
    if abs(rest_base) < 1e-9:
        return "一共%s，每%s装%s，正好装满%s%s。" % (
            shown_total, quant, shown_each, count, quant)
    return "一共%s，每%s装%s，能装满%s%s，还剩%s%s。" % (
        shown_total, quant, shown_each, count, quant,
        _fmt(rest_base / scale), total_unit)


_CONVERSIONS = {
    "毫米": ("length", 0.001), "厘米": ("length", 0.01), "米": ("length", 1.0),
    "公里": ("length", 1000.0), "千米": ("length", 1000.0),
    "克": ("mass", 1.0), "斤": ("mass", 500.0), "公斤": ("mass", 1000.0),
    "千克": ("mass", 1000.0), "吨": ("mass", 1000000.0),
    "毫升": ("volume", 1.0), "升": ("volume", 1000.0),
    "秒": ("time", 1.0), "分钟": ("time", 60.0), "小时": ("time", 3600.0),
    "天": ("time", 86400.0),
    "毛": ("money", 0.1), "角": ("money", 0.1), "元": ("money", 1.0),
}
_CONV_RE = re.compile(
    r"(?P<val>%s)\s*(?P<src>%s)\s*(?:等于|是|换算成|换成|合|相当于)\s*"
    r"(?:多少|几)?\s*(?P<dst>%s)"
    % (_NUM_TOKEN, "|".join(sorted(_CONVERSIONS, key=len, reverse=True)),
       "|".join(sorted(_CONVERSIONS, key=len, reverse=True))))


def _solve_convert(text):
    match = _CONV_RE.search(text)
    if not match:
        return None
    value = _value(match.group("val"))
    src = _CONVERSIONS.get(match.group("src"))
    dst = _CONVERSIONS.get(match.group("dst"))
    if value is None or not src or not dst or src[0] != dst[0]:
        return None
    result = value * src[1] / dst[1]
    return "%s%s等于%s%s。" % (_fmt(value), match.group("src"), _fmt(result), match.group("dst"))


def _people(text):
    found = None
    for match in _NUM_QUANT_RE.finditer(text):
        if match.group("quant") != "人":
            continue
        value = _value(match.group("num"))
        if value and 2 <= value <= 60:
            found = value
    return found


def _solve_money_sum(text):
    hits = list(_MONEY_RE.finditer(text))
    if not hits:
        return None
    total = sum(_signed_amount(text, match) for match in hits)
    if abs(total) < 1e-9:
        return None
    people = _people(text)
    if people and _SPLIT_RE.search(text):
        per = total / people
        return "加起来一共%s元，%d个人平摊每人%s元。" % (_fmt(total), int(people), _fmt(per))
    return "这些费用加起来一共%s元。" % _fmt(total)


_SOLVERS = (
    _solve_multiple,
    _solve_clock,
    _solve_discount,
    _solve_tier,
    _solve_container,
    _solve_convert,
    _solve_unit_price,
    _solve_money_sum,
)


def answer(history, memory):
    if not history or len(history) != 1:
        return None
    text = history[0]
    if not isinstance(text, str):
        return None
    text = text.strip()
    if len(text) < 4 or not _QUESTION_RE.search(text):
        return None
    # 材料里带「项（+价）」的加购清单属选项筛选题，交给材料子模块核对档位，不做金额累加。
    if re.search(r"[（(]\s*[+＋]\s*%s\s*元" % _NUM_TOKEN, text):
        return None
    for solver in _SOLVERS:
        try:
            reply = solver(text)
        except Exception:
            reply = None
        if reply:
            return 1.0, reply
    return None
