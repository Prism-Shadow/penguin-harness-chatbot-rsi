"""多轮指代消解：末轮用单数指代问"它在哪/押金多少" => 回到前文用户轮定唯一对象。

只读用户轮（history[0::2]）：
  * 候选地点条目 = 用户轮里「标签 + 在/去 + 地点」的并列片段；
  * 目标先按后文的明确点名（只去借收音麦）定，再按首轮的去向物品语义归到对应分区；
  * 无法唯一确定、或末轮属于改口/撤回时返回 None 让路给 revision / 其他席位。
"""
from __future__ import annotations

import re

_Q_RE = re.compile(r"[?？]|来着|吗\s*$|呢\s*$")
_REF_Q_RE = re.compile(
    r"它|这个|那个|这些|这种|该|哪儿|哪里|在哪|哪个|什么位置|什么地方|地点|押金|几楼|怎么走|怎么去"
)
_REVISE_RE = re.compile(r"改口|改成|改选|改为|换成|撤回|不去了|不借了|不买了|改主意|取消|算了")

_LOC_MARK = re.compile(
    r"(?:在|位于|设在|去|到|往)"
    r"([^，。；、！？\s：:]{1,14}(?:号摊位|摊位|号|室|楼|厅|馆|窗口|柜台|区|台))"
)
_DEPOSIT_RE = re.compile(r"押金\s*(\d+(?:\.\d+)?)\s*(?:元|块钱|块)?")
_PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块钱|块)")

_VERBS = (
    "淘|买|借|租|取|领|拿|挑|选|办|修|配|收|找|换|打印|复印|寄|存|试|缴|交|挂|洗|"
    "报名|订|装|改|问|查|扫|补|办|理"
)
_INTENT_RE = re.compile(
    r"(?:(?:打算|想|准备|计划|只|就|还要|要))?(?:去|来)?"
    r"(" + _VERBS + r")"
    r"(?:(?:[一二两三四五六七八九十]|几)(?:个|件|本|套|台|部|份|张|只|双|种|款|条)|个|件|本|套|台|部|份|张|只|双|种|款|条)?"
    r"([^，。；、！？\s：:]{1,12})"
)
_INTENT_FLAG = re.compile(r"(?:打算|准备|计划|想|要|只|就|还要)(?:去|来)?(?:" + _VERBS + r")")
_ITEM_STOP = re.compile(r"有|是|的|要|会|就|还|在|去|来|能|可以|吗|呢|吧")
_PRONOUN_ITEM = re.compile(r"^(?:它|他|她|这|那|该|其|此)")

_DELIMS = "，。；、！？：:;,\n"
_TRAIL_LABEL = re.compile(r"(?:号摊位|摊位|窗口|柜台|馆|厅|台|处|点|区|号)$")
_LEAD_LABEL = re.compile(r"^(?:还有|另外|同时|而且|以及|和|再有|其余|只|就|再去|去|到|在)")
_LEAD_VERB = re.compile(r"^(?:" + _VERBS + r")")

# 通用品类锚点：把"用户想去弄的物品"归到常见的分区/柜台语义词，换物品换场景仍可复用。
_GENRE = (
    ("book", ("旧书", "书", "册", "报", "杂志", "籍", "画", "漫画", "小说", "教材", "词典", "图录")),
    ("appliance", ("家电", "电器", "机", "电", "炉", "锅", "扇", "壶", "冰", "洗", "熨", "空调", "烤", "微波", "电视")),
    ("clothes", ("衣", "裤", "裙", "衫", "鞋", "帽", "袜", "围巾", "外套", "毛衣")),
    ("toy", ("玩具", "娃娃", "积木", "乐高", "棋", "拼图")),
    ("digital", ("手机", "电脑", "相机", "平板", "耳机", "键盘", "鼠标", "充电", "数据线", "数码", "硬盘")),
    ("furniture", ("桌", "椅", "柜", "床", "沙发", "床垫", "收纳箱")),
    ("sports", ("球", "球拍", "跳绳", "哑铃", "瑜伽", "单车", "滑板")),
    ("music", ("琴", "吉他", "鼓", "笛", "曲谱")),
    ("food", ("蔬菜", "水果", "肉", "零食", "饮料", "茶叶", "酒", "饼干", "糖果")),
    ("kitchen", ("碗", "盘", "菜刀", "铲", "筷", "砧板")),
    ("tools", ("工具", "扳手", "螺丝", "锤子")),
)
_STOP_CHARS = set("的了个一二手新旧些点这那它和与及")


def _user_turns(turns):
    return [str(t) for t in tuple(turns or ())[0::2]]


def _fmt(value):
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return ("%.2f" % value).rstrip("0").rstrip(".")


def _core(label):
    text = _LEAD_LABEL.sub("", label or "")
    text = _LEAD_VERB.sub("", text)
    text = _TRAIL_LABEL.sub("", text)
    return text.strip(" 　的")


def _options(users):
    opts = []
    for index, turn in enumerate(users):
        marks = list(_LOC_MARK.finditer(turn))
        for pos, mark in enumerate(marks):
            head = turn[:mark.start()]
            for delim in _DELIMS:
                head = head.rsplit(delim, 1)[-1]
            label = _LEAD_LABEL.sub("", head.strip())
            stop = marks[pos + 1].start() if pos + 1 < len(marks) else len(turn)
            tail = turn[mark.end():stop]
            deposit = _DEPOSIT_RE.search(tail)
            opts.append(
                {
                    "turn": index,
                    "label": label,
                    "core": _core(label),
                    "loc": mark.group(1).strip(),
                    "deposit": float(deposit.group(1)) if deposit else None,
                }
            )
    out = []
    for opt in opts:
        if opt["loc"] and not any(o["loc"] == opt["loc"] and o["core"] == opt["core"] for o in out):
            out.append(opt)
    return out


def _clean_item(raw):
    text = _ITEM_STOP.split(raw)[0].strip(" 　的个")
    if _PRONOUN_ITEM.match(text):
        return ""
    return text if len(text) >= 2 else ""


def _items(users, last):
    found = []
    for index, turn in enumerate(users):
        for mark in _INTENT_RE.finditer(turn):
            item = _clean_item(mark.group(2))
            if not item:
                continue
            flagged = bool(_INTENT_FLAG.search(turn[: mark.end()]))
            weight = 2 if flagged else 1
            if index == len(users) - 1 and turn == last:
                weight = 1
            found.append({"verb": mark.group(1), "item": item, "weight": weight})
    return found


def _vector(text):
    return {name: sum(text.count(anchor) for anchor in anchors) for name, anchors in _GENRE}


def _affinity(item, label):
    if not item or not label:
        return 0
    iv = _vector(item)
    lv = _vector(label)
    score = 3 * sum(count * lv.get(name, 0) for name, count in iv.items())
    shared = {ch for ch in item if ch in label and ch not in _STOP_CHARS}
    return score + len(shared)


def _explicit(opts, users):
    hits = []
    for opt in opts:
        core = opt["core"]
        if len(core) < 2:
            continue
        later = users[opt["turn"] + 1: -1]
        if any(core in turn or opt["label"] in turn for turn in later):
            hits.append(opt)
    return hits


def _by_affinity(opts, items):
    scored = []
    for opt in opts:
        best = 0
        for entry in items:
            best = max(best, _affinity(entry["item"], opt["core"] + opt["label"]) * entry["weight"])
        scored.append((best, opt))
    top = max(score for score, _ in scored) if scored else 0
    if top <= 0:
        return []
    winners = [opt for score, opt in scored if score == top]
    return winners


def _resolve(turns):
    users = _user_turns(turns)
    if len(users) < 2:
        return None
    last = users[-1]
    if not last or not _Q_RE.search(last) or not _REF_Q_RE.search(last):
        return None
    if _REVISE_RE.search(last):
        return None
    opts = _options(users)
    if len(opts) < 2:
        return None
    explicit = _explicit(opts, users)
    if len(explicit) == 1:
        chosen = explicit[0]
    elif len(explicit) > 1:
        return None
    else:
        winners = _by_affinity(opts, _items(users, last))
        if len(winners) != 1:
            return None
        chosen = winners[0]
    item = ""
    verb = ""
    for entry in _items(users, last):
        if entry["weight"] >= 2 and _affinity(entry["item"], chosen["core"] + chosen["label"]) > 0:
            item, verb = entry["item"], entry["verb"]
            break
    if not item:
        for entry in _items(users, last):
            if _affinity(entry["item"], chosen["core"] + chosen["label"]) > 0:
                item, verb = entry["item"], entry["verb"]
                break
    if not verb:
        lead = _LEAD_VERB.match(chosen["label"] or "")
        verb = lead.group(0) if lead else "找"
    return chosen, item, verb


def analyze(turns):
    """并入 memory['facts']：前文并列候选地点与命中的唯一对象。"""
    resolved = _resolve(turns)
    if resolved is None:
        return None
    chosen, item, _verb = resolved
    users = _user_turns(turns)
    return {
        "options": [{"core": o["core"], "loc": o["loc"]} for o in _options(users)],
        "picked": {"core": chosen["core"], "loc": chosen["loc"], "item": item},
    }


def answer(turns, memory=None):
    resolved = _resolve(turns)
    if resolved is None:
        return None
    chosen, item, verb = resolved
    core, loc = chosen["core"], chosen["loc"]
    last = _user_turns(turns)[-1]
    if item and core and core not in item and item not in core:
        text = f"您想{verb}的{item}属于{core}，在{loc}"
    elif item:
        text = f"您要{verb}的{item}在{loc}"
    else:
        text = f"您要找的在{loc}"
    if chosen["deposit"] is not None and re.search(r"押金|多少|费用|交", last):
        text += f"，押金{_fmt(chosen['deposit'])}元"
    return 1.0, text + "。"
