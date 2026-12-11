"""单轮材料条款推理：计时计费、排除条款原价、清单兑换配额与分区资格筛选。

入口只处理 len(history) == 1 且末句带疑问特征的单轮材料题，命中统一返回 1.0 分。
四个算子只依赖条款句法槽位（免费期 / 计费单位 / 进位与封顶 / 排除词 / 兑换配额 /
分区标签 + 括号资格 / 用户持有或缺失的条件），不绑定场所名、物品名或具体数值，
换场景、换数字仍可复用；结构不成立时返回 None 让路给其它子技能。
"""
from __future__ import annotations

import re
from math import ceil

__all__ = ["answer"]

_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000}

_NUM = r"(?:[0-9]+(?:\.[0-9]+)?|[零一二三四五六七八九十百千两]+)"
_MONEY_RE = re.compile(r"(?P<num>%s)\s*(?P<unit>元|块钱|块)" % _NUM)
_STOP_CHARS = set("的了着过和与及还有一二三四五六七八九十零两每一个些这那我你他她它是在为把"
                  "就都也又如若并共满每每")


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
    return ("%.2f" % value).rstrip("0").rstrip(".") or "0"


def _grams(text, size=2):
    clean = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", text or "")
    out = set()
    for index in range(len(clean) - size + 1):
        gram = clean[index:index + size]
        if any(ch in _STOP_CHARS for ch in gram):
            continue
        out.add(gram)
    return out


def _user_part(text):
    """材料引用段之后的用户自述段：优先从最后一个右引号后切，否则取无分区标签的句子。"""
    cut = max(text.rfind(ch) for ch in "”」』\"")
    if cut >= 0:
        return text[cut + 1:]
    kept = [seg for seg in re.split(r"(?<=[。！？!?])", text) if not _LABEL_RE.search(seg)]
    return "".join(kept)


# ---------------------------------------------------------------- ① 计时计费

_DUR_UNIT = {"半小时": 30.0, "分钟": 1.0, "小时": 60.0, "钟头": 60.0, "天": 1440.0}
_DUR_TOKEN = re.compile(r"(?P<num>%s)\s*个?\s*(?P<unit>半小时|分钟|小时|钟头|天)" % _NUM)
_FREE_RE = re.compile(
    r"(?:前|头|首)?\s*(?P<num>%s)\s*个?\s*(?P<unit>分钟|小时|钟头)\s*(?:内|以内|之内)"
    r"[^。；;，,]{0,10}?(?:免费|不收费|不计费|免收)" % _NUM)
_RATE_RE = re.compile(
    r"每\s*(?P<num>%s)?\s*个?\s*(?P<unit>半小时|分钟|小时|钟头|天)\s*"
    r"(?P<price>%s)\s*(?:元|块钱|块)" % (_NUM, _NUM))
_ROUND_RE = re.compile(r"不足\s*(?:一)?\s*个?\s*(?:半小时|分钟|小时|钟头|天)[^。；;，,]{0,8}?按")
_CAP_RE = re.compile(r"(?:封顶|最多收|最多扣|上限|最高收)\s*(?P<cap>%s)\s*(?:元|块钱|块)" % _NUM)
_WHOLE_RE = re.compile(r"第\s*[1一]\s*分钟|从一开始|从借出(?:开始|起|第一)|全程计费|从计费开始")
_USAGE_MARK = re.compile(
    r"(?:用了|使用了|实际用(?:了)?|一共用(?:了)?|总共用(?:了)?|花了|骑(?:了)?|停(?:了)?|"
    r"开了|充了|借了|待了)")


def _dur_text(minutes):
    minutes = int(round(minutes))
    hour, minute = divmod(minutes, 60)
    if hour and minute:
        return "%d小时%d分钟" % (hour, minute)
    if hour:
        return "%d小时" % hour
    return "%d分钟" % minute


def _solve_metered(text):
    """免费期 + 计费单位 + 不足进位 + 封顶：按实际使用时长折算计费单位再乘单价。"""
    rate = _RATE_RE.search(text)
    if not rate or not re.search(r"计费|收费|按每|扣", text):
        return None
    unit_word = rate.group("unit")
    unit_min = _DUR_UNIT[unit_word]
    price = _value(rate.group("price"))
    if not price:
        return None
    free_min = 0.0
    free = _FREE_RE.search(text)
    if free:
        size = _DUR_UNIT[free.group("unit")]
        amount = _value(free.group("num"))
        if amount is not None:
            free_min = amount * size
    usage = None
    for mark in _USAGE_MARK.finditer(text):
        window = text[mark.end():mark.end() + 16]
        total = 0.0
        for token in _DUR_TOKEN.finditer(window):
            amount = _value(token.group("num"))
            if amount:
                total += amount * _DUR_UNIT[token.group("unit")]
        if total > 0:
            usage = total
            break
    if not usage:
        return None
    if not free_min and not re.search(r"每\s*个?\s*(?:半小时|分钟|小时|钟头|天)", text):
        return None
    billable = usage if _WHOLE_RE.search(text) else max(usage - free_min, 0.0)
    if billable <= 0:
        return "在%s内归还，不收费。" % _dur_text(free_min)
    units = ceil(billable / unit_min - 1e-9) if _ROUND_RE.search(text) else billable / unit_min
    total = units * price
    capped = False
    cap = _CAP_RE.search(text)
    if cap:
        limit = _value(cap.group("cap"))
        if limit is not None and total > limit:
            total = limit
            capped = True
    body = "%s按每%s%s元计费" % (_dur_text(usage), unit_word, _fmt(price))
    if _ROUND_RE.search(text):
        body += "，不足%s按%s算成%s个计费单位" % (unit_word, unit_word, _fmt(units))
    else:
        body += "，合%s个计费单位" % _fmt(units)
    if capped:
        body += "，封顶后按%s元收" % _fmt(total)
    else:
        body += "，%s×%s=%s元" % (_fmt(units), _fmt(price), _fmt(total))
    return "会被扣%s元：%s。" % (_fmt(total), body)


# ---------------------------------------------------------------- ② 排除条款原价

_MODE_RE = re.compile(r"打包|外带|带走|外卖|外送|自取|堂食以外|另打包")
_EXCLUDE_PRICE_RE = re.compile(
    r"(?P<mode>打包|外带|带走|外卖|外送|自取|堂食以外)"
    r"[^。；;，,]{0,12}?(?:一律|一律按|按|照|都按|只按)?\s*"
    r"(?:原价|不享|不打折|不参与|不折|无折扣)")


def _solve_exclude_price(text):
    """材料给出优惠档位但同时写明某形态「一律原价/不享折扣」时，按原价结算。"""
    rule = _EXCLUDE_PRICE_RE.search(text)
    if not rule:
        return None
    mode = rule.group("mode")
    user = _user_part(text)
    if mode not in user and not any(word in user for word in ("打包", "外带", "带走", "外卖")):
        return None
    base = None
    for match in _MONEY_RE.finditer(text):
        value = _value(match.group("num"))
        if value is None:
            continue
        head = text[max(0, match.start() - 6):match.start()]
        if "原价" in head:
            base = value
            break
        if base is None:
            base = value
    if base is None:
        return None
    if not re.search(r"付|花|收|扣|多少|价", text[-40:]):
        return None
    return "要付原价%s元，因为%s一律按原价，不享受折扣。" % (_fmt(base), mode)


# ---------------------------------------------------------------- ③ 清单兑换配额

_QUOTA_RE = re.compile(
    r"每\s*(?:捐|买|集|消费|凑|攒)?\s*满\s*(?P<per>%s)\s*(?P<unit>本|件|个|册|张|份|瓶|盒|斤|公斤)?"
    r"[^。；;]{0,16}?(?:可|能|即可)?\s*(?:兑换|换|赠送|送|得|领)\s*"
    r"(?P<gain>%s)\s*(?P<gunit>张|个|份|杯|瓶|件|本)?\s*"
    r"(?P<gname>[\u4e00-\u9fa5]{0,10}?)(?=[，。；、！？）」”\"]|$)" % (_NUM, _NUM))
_EXCLUDE_CAT_RE = re.compile(r"不收|不接收|不予接收|不接受|拒收|不收受|概不接收")
_RECEIVE_RE = re.compile(r"仅接收|只接收|仅收|只收|接收|限于|仅限|只限")
_ENTRY_SPLIT = re.compile(r"[、，,和及以及]|还有")
_ITEM_RE = re.compile(
    r"(?P<num>%s)\s*(?P<unit>本|件|册|个|套|张|份|盒|瓶|包)\s*"
    r"(?P<desc>[^，。、；！？0-9]{1,18})" % _NUM)


def _entries(segment, lead_res):
    text = segment
    for pattern in lead_res:
        cut = pattern.search(text)
        if cut:
            text = text[cut.end():]
            break
    out = []
    for part in _ENTRY_SPLIT.split(text):
        part = part.strip(" 　的。；：:（()）")
        if len(part) >= 2:
            out.append(part)
    return out


def _solve_quota(text):
    """排除类目先剔除，再按「每满 N 换 M」把合格数量折算成兑换份数。"""
    quota = _QUOTA_RE.search(text)
    if not quota:
        return None
    per = _value(quota.group("per"))
    gain = _value(quota.group("gain"))
    if not per or not gain:
        return None
    if not re.search(r"张|杯|份|个|件|瓶", quota.group("gunit") or ""):
        return None
    segments = [seg for seg in re.split(r"[。；;]", text) if seg.strip()]
    rejected = []
    accepted = []
    for segment in segments:
        if _EXCLUDE_CAT_RE.search(segment):
            rejected = _entries(segment.split(_EXCLUDE_CAT_RE.search(segment).group(0))[0],
                                (_RECEIVE_RE,))
            continue
        if _RECEIVE_RE.search(segment) and not accepted:
            accepted = _entries(segment, (_RECEIVE_RE,))
    for name in list(accepted):
        if "每" in name or "兑换" in name:
            accepted.remove(name)
    user = _user_part(text)
    items = []
    for match in _ITEM_RE.finditer(user):
        count = _value(match.group("num"))
        desc = match.group("desc").strip()
        if count and len(desc) >= 2:
            items.append((count, desc, match.group("unit")))
    if not items:
        return None
    keep = 0
    drop = 0
    unit_word = items[0][2]
    for count, desc, _unit in items:
        grams = _grams(desc)
        blocked = any(_grams(entry) & grams for entry in rejected)
        if blocked:
            drop += count
            continue
        if accepted and not any(_grams(entry) & grams for entry in accepted):
            continue
        keep += count
    vouchers = int(keep // per) * gain
    gunit = quota.group("gunit") or "张"
    gname = (quota.group("gname") or "").strip(" 　的")
    if vouchers <= 0:
        return "合格的一共%s%s，还不够每满%s%s换%s%s，这次换不到。" % (
            _fmt(keep), unit_word, _fmt(per), unit_word, _fmt(gain), gunit)
    head = "能换%s%s%s" % (_fmt(vouchers), gunit, gname)
    body = head + "："
    if drop:
        body += "%s%s不符合要求先不收，" % (_fmt(drop), unit_word)
    body += "合格的一共%s%s，每满%s%s换%s%s。" % (
        _fmt(keep), unit_word, _fmt(per), unit_word, _fmt(gain), gunit)
    return body


# ---------------------------------------------------------------- ④ 分区资格筛选

_LABEL_RE = re.compile(
    r"(?P<label>[A-Za-z0-9]{1,3}\s*(?:区|室|厅|楼|号|班|窗口|柜台|档|馆|层)"
    r"|[一二三四五六七八九十]{1,3}\s*(?:号|区|厅|楼|窗口|柜台|档|间|室))")
_FORBID_RE = re.compile(r"严禁|禁止|不得|不能|不准|不允许|不可|一?律不")
_REQUIRE_RE = re.compile(r"需|必须|须|要求|只能用|只能使用|要用")
_PAREN_RE = re.compile(r"[（(](?P<body>[^）)]*)[）)]")
_CLAUSE_SPLIT = re.compile(r"[，,。；;！!？?、]")
_ELECTRONIC = ("电脑", "笔记本", "手机", "平板", "相机", "游戏机", "耳机", "电子",
               "充电", "显示", "电视", "键鼠", "音响", "投影", "手环", "手表")
# 泛类名（电子设备/食品/图书…）与其成员词：条款写类别、用户说具体物品时也能配对。
_FAMILY = (
    ("电子", ("电子", "电脑", "笔记本", "手机", "平板", "相机", "耳机", "键盘", "鼠标",
              "充电", "电视", "音响", "投影", "游戏机", "主机", "显示", "电扇", "电炉")),
    ("食品", ("食品", "食物", "零食", "饮料", "吃的", "餐", "饭", "水果", "糖")),
    ("图书", ("图书", "读物", "书", "册", "籍", "杂志", "绘本", "名著")),
    ("宠物", ("宠物", "猫", "狗", "仓鼠", "兔子")),
)
_ANTONYM = {
    "静音": ("普通", "有声", "响声", "机械", "非静音", "响的"),
    "无声": ("普通", "有声", "响的"),
    "无糖": ("加糖", "含糖", "甜的"),
    "室内": ("户外", "露天"),
}
_POSSESSION = re.compile(r"带|拿|有|穿|用|背|拎|带的是|拿着")


def _clause_of(text, token):
    for part in _CLAUSE_SPLIT.split(text):
        if token in part:
            return part
    return text


def _strip_lead(text):
    text = re.sub(r"^(?:携带|带进|带入|带|使用|用|在|任何|其他|其它|所有|一切|将|再|的|"
                  r"一个|一副|一把|一台|一只|一本)+", "", text or "")
    return text.strip(" 　的")


def _family(text):
    hits = set()
    for name, members in _FAMILY:
        if any(word in text for word in members):
            hits.add(name)
    return hits


def _same_class(left, right):
    if _grams(left) & _grams(right):
        return True
    if any(word in left and word in right for word in _ELECTRONIC):
        return True
    return bool(_family(left) & _family(right))


def _forbidden_hit(rule, user):
    for clause in _CLAUSE_SPLIT.split(rule):
        mark = _FORBID_RE.search(clause)
        if not mark:
            continue
        for token in _ENTRY_SPLIT.split(_strip_lead(clause[mark.end():])):
            token = token.strip(" 　的")
            if len(token) < 2:
                continue
            for item in _ENTRY_SPLIT.split(user):
                if len(item) < 2 or not _same_class(token, item):
                    continue
                if re.search(r"没|没有|不带|不带|忘|缺", item[:item.find(token) if token in item else 0][-6:]
                             or item):
                    if re.search(r"(?:没带|没有|不带|忘带|缺)[^，。]{0,6}" + re.escape(token), item):
                        continue
                return True
    return False


def _requirement_hit(rule, user):
    for clause in _CLAUSE_SPLIT.split(rule):
        mark = _REQUIRE_RE.search(clause)
        if not mark:
            continue
        for token in _ENTRY_SPLIT.split(_strip_lead(clause[mark.end():])):
            token = token.strip(" 　的")
            if len(token) < 2:
                continue
            head = token[-2:]
            if head not in user:
                continue
            window = _clause_of(user, head)
            for modifier, antonyms in _ANTONYM.items():
                if modifier in token and any(anti in window for anti in antonyms):
                    return True
            if re.search(r"(?:没带|没有|不带|忘带|缺)[^，。]{0,6}" + re.escape(head), window):
                return True
    return False


def _solve_option_rules(text):
    """材料按区/柜台给出括号资格条件，用户自述持有或缺失的条件，筛出唯一可行项。"""
    marks = list(_LABEL_RE.finditer(text))
    if len(marks) < 2:
        return None
    if not re.search(r"哪|哪个|哪一|只能去|应该去|去哪儿|去哪里|可以去", text[-40:]):
        return None
    user = _user_part(text)
    if not user or not _POSSESSION.search(user):
        return None
    blocks = []
    for index, mark in enumerate(marks):
        start = mark.end()
        stop = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        blocks.append((mark.group("label").strip(), text[start:stop]))
    survivors = []
    for label, block in blocks:
        rules = "，".join(match.group("body") for match in _PAREN_RE.finditer(block))
        head = re.split(r"[（(，。；、]", block)[0]
        name = re.sub(r"^[\s]*(?:为|是|属于)?[\s]*", "", head).strip(" 　的")
        name = re.split(r"[」”\"。]", name)[0]
        if not rules:
            survivors.append((label, name, False))
            continue
        bad = _forbidden_hit(rules, user) or _requirement_hit(rules, user)
        if not bad:
            survivors.append((label, name, False))
    if len(survivors) != 1:
        return None
    label, name, _ = survivors[0]
    if name and 2 <= len(name) <= 12:
        return "按规定你只能去%s（%s）。" % (label, name)
    return "按规定你只能去%s。" % label


_SOLVERS = (_solve_metered, _solve_exclude_price, _solve_quota, _solve_option_rules)


def answer(history, memory):
    if not history or len(history) != 1:
        return None
    text = history[0]
    if not isinstance(text, str):
        return None
    text = text.strip()
    if len(text) < 12:
        return None
    tail = text[-48:]
    if not re.search(r"[?？]|多少|几|哪|什么|怎么|应该|要付|会扣|得付|能换|能装|够不够", tail):
        return None
    for solver in _SOLVERS:
        try:
            reply = solver(text)
        except Exception:
            reply = None
        if reply:
            return 1.0, reply
    return None
