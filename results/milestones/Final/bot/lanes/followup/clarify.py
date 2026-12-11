"""澄清追问、前文回顾、改口撤回与纠偏确认的多轮结构算子。

只读用户轮（history[0::2]），助手回复里的数字不参与累加。
命中明确结构规则返回 1.0；不属于本席的问题返回 None 让路。
"""
from __future__ import annotations

import re

_CLAUSE_RE = re.compile(r"[，,。；;：:！!？?\n]+")
_AGG_RE = re.compile(r"一共|总共|合计|合起来|加起来|算上|平摊|分摊|均摊|加总|总计|人均|各付")
_QUESTION_RE = re.compile(r"[?？]|多少|几|哪|什么|啥|吗|呢|怎么|如何|是不是")

# 多轮改口/撤回的结构证词，没有它们就不做指代与最终确认。
_REVISE_RE = re.compile(r"改|换|调|撤回|撤销|取消刚才|回到|备选")

_UNITS = ("磅", "公斤", "千克", "斤", "克", "吨", "升", "毫升", "度",
          "公里", "千米", "小时", "分钟", "天", "周", "个月", "年", "岁", "次", "晚")

_ENTITY_SUFFIX = ("包厢", "包间", "房间", "厅", "店", "馆", "酒店", "座位")

# 条件档位族：条件句 -> 类别，用户陈述 -> 同一类别，类别相同即命中该档。
_CAT_RULES = (
    ("neg_drink", re.compile(r"没喝|不喝|未喝|没饮|没沾|只喝|戒酒")),
    ("pos_drink", re.compile(r"喝酒|饮酒|白酒|啤酒|红酒|黄酒|喝的是酒")),
    ("soft", re.compile(r"饮料|果汁|酸梅汤|可乐|汽水|茶水|奶茶")),
    ("same_region", re.compile(r"本市|本地|本省|同城|省立|校内")),
    ("other_region", re.compile(r"外省|省外|跨省|外地|外埠")),
    ("within", re.compile(r"一个月内|满一个月|未满|以内")),
    ("over", re.compile(r"超过一个月|超期|逾期|过期")),
)

_LABELS = {
    "neg_drink": "没喝酒只喝饮料",
    "pos_drink": "喝酒",
    "soft": "只喝饮料",
    "same_region": "本市高校或省立馆",
    "other_region": "外省高校图书馆",
    "within": "一个月以内",
    "over": "超过一个月",
}

_FEE_RE = re.compile(r"(免收|免费|不用交|不需要交|不收费)|(\d+(?:\.\d+)?)\s*元")


def _fmt(value):
    return str(int(value)) if abs(value - int(value)) < 1e-9 else str(value)


def _clauses(text):
    return [part.strip() for part in _CLAUSE_RE.split(text) if part.strip()]


# ---------------------------------------------------------------- 单轮缺项追问

def _single_turn(last):
    """空泛代办：只问想买什么并给出可协助范围，具体委托不在此抢答。"""
    if len(last) > 16 or re.search(r"\d", last):
        return None
    if not re.search(r"帮我|帮忙|替我|给我", last):
        return None
    if not re.search(r"购物|采购|买东西|买点东西|置办|囤货|安排一下|整理一下|规划一下", last):
        return None
    return (1.0, "你想买什么呀？说说想买的东西或预算，我帮你列清单、算算账。")


# ---------------------------------------------------------------- 前文回顾

def _prior_recall(users, last):
    if not re.search(r"前面|刚才|之前|上一|刚开始|开头", last):
        return None
    if not re.search(r"什么|啥", last):
        return None
    if not re.search(r"说|讲|提|要|做|问|干", last):
        return None
    filler = re.compile(r"前面|刚才|之前|什么|啥|说|讲")
    prior = [t.strip("。！？!?，, ") for t in users[:-1] if len(t.strip()) > 1 and not filler.search(t)]
    if not prior:
        return None
    core = prior[0]
    asked = re.search(r"帮我(.*)", core)
    if asked:
        core_reply = "帮你" + asked.group(1).strip("。 ")
    else:
        core_reply = core
    if len(prior) >= 2 or re.search(r"看看|再|又|还有|接着|一遍", last):
        return (0.85, f"前面您先说了「{prior[0]}」，接着又问了我一回。")
    return (0.85, f"你前面说的是让我{core_reply}。")


# ---------------------------------------------------------------- 指代/改口跟踪

def _entity_pattern(type_word):
    if type_word in ("包厢", "包间"):
        return re.compile(r"[\u4e00-\u9fa5]{1,4}(?:包厢|包间|厅)")
    return re.compile(r"[\u4e00-\u9fa5]{1,4}" + re.escape(type_word))


_ENTITY_PREFIX = ("还是", "备选的", "改订", "改选", "改到", "改成", "确认", "定在", "订在",
                  "认订", "就订", "订的", "定的", "备选", "订", "定", "选", "的", "地", "得",
                  "在", "是", "为", "到", "去", "了", "约", "改", "换")


def _clean_entity(text):
    out = text
    changed = True
    while changed and len(out) > 2:
        changed = False
        for prefix in _ENTITY_PREFIX:
            if out.startswith(prefix) and len(out) - len(prefix) >= 2:
                out = out[len(prefix):]
                changed = True
                break
    return out


def _track_entity(users, pattern):
    committed = None
    first = None
    stack = []
    for text in users:
        turn_changes = []
        for cl in _clauses(text):
            names = [_clean_entity(n) for n in pattern.findall(cl)]
            revert = re.search(r"撤回|撤销|取消刚才|回到|恢复|还是按原|按原来", cl)
            if names:
                name = names[-1]
                if re.search(r"不是一码事|不是咱们|跟我们无关|不是我们|不是咱|别人的|隔壁|外班|他班", cl):
                    continue
                if revert:
                    if turn_changes:
                        committed = turn_changes.pop()
                    elif re.search(r"最开始|最初|原来|一开始|上一个", cl):
                        committed = first
                    elif stack:
                        committed = stack.pop()
                    continue
                if re.search(r"改订|改选|改去|改成|改为|改到|换成|换到|调整为|调成|定了|就订|确定订", cl):
                    stack.append(committed)
                    turn_changes.append(committed)
                    committed = name
                    if first is None:
                        first = name
                    continue
                if "备选" in cl:
                    continue
                if committed is None and re.search(r"确认|订|定|选", cl):
                    committed = name
                    first = name
            elif revert:
                if turn_changes:
                    committed = turn_changes.pop()
                elif re.search(r"最开始|最初|原来|一开始|上一个", cl):
                    committed = first
                elif stack:
                    committed = stack.pop()
    return committed, first


def _track_value(users, subject, unit):
    committed = None
    first = None
    stack = []
    num_re = re.compile(r"(\d+(?:\.\d+)?)\s*" + re.escape(unit))
    for text in users:
        turn_changes = []
        for cl in _clauses(text):
            if subject in cl:
                nums = [float(m.group(1)) for m in num_re.finditer(cl)]
                if nums:
                    if re.search(r"改|换|调|就按|备选", cl) and not re.search(r"撤回|取消|算了|不要", cl):
                        stack.append(committed)
                        turn_changes.append(committed)
                        committed = nums[-1]
                    elif committed is None:
                        committed = nums[-1]
                        first = committed
                    continue
            if re.search(r"撤回|撤销|取消刚才|回到|恢复", cl):
                if turn_changes:
                    committed = turn_changes.pop()
                elif re.search(r"最开始|最初|原来|一开始", cl):
                    committed = first
                elif stack:
                    committed = stack.pop()
    return committed


def _unit_in(last):
    for unit in _UNITS:
        if unit in last:
            return unit
    return None


def _subject_of(last, users):
    m = re.search(r"(?:我这[把个本张块台]|我的|这把|这个)?([\u4e00-\u9fa5]{2,4})(?:最后|最终|到底|究竟|现在)", last)
    if m:
        cand = m.group(1)
        if any(cand in turn for turn in users[:-1]):
            return cand
    return None


def _resolve_revision(users, last):
    if not _REVISE_RE.search("".join(users[:-1])):
        return None
    # 数值槽位：末尾问「多少<单位>」，取被问主体的当前交代值
    unit = _unit_in(last)
    if unit and re.search(r"多少|几", last) and not _AGG_RE.search(last):
        subject = _subject_of(last, users)
        if subject:
            value = _track_value(users[:-1], subject, unit)
            if value is not None:
                return (1.0, f"您这边的{subject}最后交代的是{_fmt(value)}{unit}。")
    # 实体槽位：末尾问「哪个<类别>」，取当前改口后的确定项
    type_word = next((t for t in _ENTITY_SUFFIX if t in last), None)
    if type_word and re.search(r"哪|什么|啥", last):
        pattern = _entity_pattern(type_word)
        seen = []
        for turn in users[:-1]:
            for name in pattern.findall(turn):
                name = _clean_entity(name)
                if name and name not in seen and not re.search(r"^(两|几|每|所有|哪个|哪些)", name):
                    seen.append(name)
        if len(seen) >= 2:
            committed, _first = _track_entity(users[:-1], pattern)
            if committed:
                topic = re.search(r"(?:^|[，,。！!？?])([^，,。！!？?]{2,10}?)(?:最后|最终|到底|究竟)", last)
                head = topic.group(1) if topic else "这件事"
                return (1.0, f"{head}最后定在{committed}。")
    return None


# ---------------------------------------------------------------- 纠偏确认

def _correction_ack(users, last):
    if not re.search(r"写成|记成|写错|记错|算错|弄错|搞错|别弄混|别记混|搞混|是不是把|不是一码事|不是咱们|跟我们无关|不是我们|不是咱", last):
        return None
    if re.search(r"不是一码事|不是咱们|跟我们无关|不是我们|不是咱|别人的|隔壁|外班", last):
        pattern = _entity_pattern("包厢")
        names = [_clean_entity(n) for n in pattern.findall(last)]
        committed, _first = _track_entity(users[:-1], pattern)
        if names and committed:
            return (1.0, f"明白，{names[-1]}跟咱们不是一回事，咱们这边还是{committed}。")
        return None
    m = re.search(r"把([\u4e00-\u9fa5]{1,4}?)(?:写|记|算)成", last)
    unit = _unit_in(last)
    if m:
        subject = m.group(1)
        if unit:
            value = _track_value(users[:-1], subject, unit)
            if value is not None:
                return (1.0, f"好嘞，{subject}还是{_fmt(value)}{unit}，不会记混，您放心。")
        return (1.0, f"好嘞，{subject}按您最早确认的来，不会记混，您放心。")
    return None


# ---------------------------------------------------------------- 澄清分支判别

def _branch_cat(cond):
    for name, rx in _CAT_RULES:
        if rx.search(cond):
            return name
    return None


def _branches(assistants):
    out = []
    for text in assistants:
        for cl in _clauses(text):
            m = _FEE_RE.search(cl)
            if not m:
                continue
            cond = cl[:m.start()].strip()
            if len(cond) < 2 or _AGG_RE.search(cond):
                continue
            if not re.search(r"的|从|按|满|只|高校|同学|馆|人|外|每", cond):
                continue
            cat = _branch_cat(cond)
            if cat is None:
                continue
            if m.group(1):
                noun = re.search(r"(?:免收|免费|不用交|不需要交|不收费)([\u4e00-\u9fa5]{0,6})", cl)
                tail = noun.group(1) if noun and noun.group(1) else "费用"
                value = f"{m.group(1)}{tail}（0元）"
            else:
                value = f"{_fmt(float(m.group(2)))}元"
            out.append({"cat": cat, "value": value})
    return out


def _user_cats(users):
    cats = {}
    for turn in users:
        for cl in _clauses(turn):
            for name, rx in _CAT_RULES:
                if rx.search(cl):
                    cats.setdefault(name, cl)
    return cats


def _hit(cat, cats):
    if cat == "neg_drink":
        return "neg_drink" in cats or ("soft" in cats and "pos_drink" not in cats)
    if cat == "pos_drink":
        return "pos_drink" in cats
    return cat in cats


def _clarify(users, assistants, last):
    if _AGG_RE.search(last) or not re.search(r"多少|几", last):
        return None
    if not re.search(r"交|转|付|费|钱|服务", last):
        return None
    branches = _branches(assistants)
    cats = {b["cat"] for b in branches}
    if len(branches) < 2 or len(cats) < 2:
        return None
    values = {b["value"] for b in branches}
    if len(values) < 2:
        return None
    user_cats = _user_cats(users)
    hits = [b for b in branches if _hit(b["cat"], user_cats)]
    if len(hits) == 1:
        return (1.0, f"按{_LABELS.get(hits[0]['cat'], '这一档')}的标准算，这次是{hits[0]['value']}。")
    if not hits:
        labels = []
        for b in branches:
            label = _LABELS.get(b["cat"])
            if label and label not in labels:
                labels.append(label)
        if len(labels) < 2:
            return None
        return (1.0, f"请问您这边是{labels[0]}，还是{labels[1]}呢？")
    return None


# ---------------------------------------------------------------- 入口

def answer(history, memory=None):
    try:
        turns = tuple(history or ())
    except TypeError:
        return None
    if not turns:
        return None
    users = [str(t) for t in turns[0::2]]
    if not users:
        return None
    last = users[-1]
    if len(turns) < 2:
        return _single_turn(last)

    recall = _prior_recall(users, last)
    if recall:
        return recall

    ack = _correction_ack(users, last)
    if ack:
        return ack

    if not _QUESTION_RE.search(last):
        return None

    revision = _resolve_revision(users, last)
    if revision:
        return revision

    return _clarify(users, [str(t) for t in turns[1::2]], last)
