"""修订席多轮子技能：位置、投递处等槽位改口后，把最新槽位落回通知/提醒/说明成稿。

只用标准库正则：只读用户轮 history[0::2]，从草稿轮抽时间、费用或截止时间、基准地点，
再从其后各用户轮抽最新的改口目的地（改到/调到/换成/投进……）与包厢名，
按“群提醒 / 问卷说明”两种受众骨架成稿；末轮不是成稿委托或缺关键槽位时放弃作答。
"""
from __future__ import annotations

import re

__all__ = ["answer"]

_CLAUSE = re.compile(r"[^，,。；;！!？?\n]+")

# 末轮必须是“重新写一条/拟一段……”这类成稿委托，并点名文种
_REWRITE = re.compile(
    r"重新(?:写|拟|起草|发|整理)|重写|改写|再写|重拟|再拟|拟一段|拟一条|拟个|写一段|写一条|写个|发一条|发一段"
)
_DOC = re.compile(r"提醒|通知|说明|文案|稿子|稿|公告|消息|短信|传单|海报|须知|告示")
# 改口撤回、候选指代、核算汇总交给别的子技能
_BLOCK = re.compile(
    r"撤回|算了|取消|不要了|候选|二选一|选哪|哪一个|哪个好|一共|总共|合计|多少钱|均摊|平摊|怎么算|谁该"
)

# 槽位改口提示词，取最后出现的一处为目标位置
_UPDATE = re.compile(
    r"改成|改到|改为|改在|改投|调到|调至|调成|换到|换成|换为|挪到|挪至|移到|移至|搬到|搬至|放到|投进|投到"
)
_LEAD_VERB = re.compile(r"^(?:投进|投到|投入|放到|放在|送去|送到|设在|是|在|到|去)+")
_TAIL_JUNK = re.compile(r"(?:了|啦|吧|呢|哦|呀|的|啊|哈)+$")
# 包厢名：包厢叫/名叫/称为……
_ROOM = re.compile(
    r"(?:包厢|包间)(?:名|名称|号|牌号)?(?:叫|是|为|改成|改为|定名(?:为)?)[“\"「]?([^，,。；;！!？?\n”\"」]{2,12})"
)
_FLOOR = re.compile(r"([一二两三四五六七八九十\d]+楼)")
# 草稿轮里的基准地点：订在/地点在……
_BASE = re.compile(r"(?:订(?:在|到|于)|地点(?:在|定在)|位置(?:在|定在)|安排在)([^，,。；;！!？?\n]{2,24})")
_BASE_NAME = re.compile(r"^(.{2,12}?)(?:[一二两三四五六七八九十\d]+楼|大厅|[东西南北]?厅|包厢|包间|门口|室|箱|内)")

_TIME = re.compile(
    r"(?:(?:这|本|下|上)?周[一二三四五六日天]|今天|明天|后天|周末)"
    r"(?:上午|下午|中午|晚上|早上|傍晚)?(?:[一二三四五六七八九十\d]{1,3}点(?:半|\d{0,2})?)?"
)
_DEADLINE = re.compile(r"在([^，,。；;：:]{2,22}?)前")
_AMT = re.compile(r"(每人|人均|每份|一位|一人)[^，,。；;！!？?\d]{0,6}?(\d+(?:\.\d+)?)\s*(元|块钱|块)?")
_NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(元|块钱|块)")
_AUD = re.compile(r"老同学|同学|同事|街坊|邻居|朋友|家人|亲戚")
_KEEP = re.compile(r"不变|别动|不动|照旧|照常|还是|原样")
_FORM = re.compile(r"问卷|填表|填写|答题卡|调查表|表格")
# 只含楼层/厅/门口这类残缺座位描述：需沿用草稿里的场地名，避免成稿地点丢名。
_BARE_SEAT = re.compile(
    r"^(?:[一二两三四五六七八九十\d]+楼|大厅|[东西南北]?厅|门口|包厢门口|包间门口|楼上|楼下)"
    r"(?:[东西南北]侧|左侧|右侧|入口|门口)?$"
)


def _users(history):
    return [t for t in history[0::2] if isinstance(t, str) and t.strip()]


def _clean(text):
    text = _TAIL_JUNK.sub("", text.strip())
    text = _LEAD_VERB.sub("", text).strip(" 　的")
    return text


def _find_update(turns):
    """取用户轮里最后一处改口目的地；同时收集最新包厢名。"""
    dest = None
    room = None
    for turn in turns[1:]:
        for clause in _CLAUSE.findall(turn):
            rm = _ROOM.search(clause)
            if rm:
                cand = _clean(rm.group(1))
                if 2 <= len(cand) <= 12:
                    room = cand
            for m in _UPDATE.finditer(clause):
                cand = _clean(clause[m.end():])
                if 2 <= len(cand) <= 24:
                    dest = cand
    return dest, room


def _find_base(turns):
    for turn in turns:
        m = _BASE.search(turn)
        if not m:
            continue
        raw = m.group(1).strip(" 　的")
        nm = _BASE_NAME.match(raw)
        name = nm.group(1) if nm else raw
        name = name.strip(" 　的")
        if 2 <= len(name) <= 12:
            return name
    return None


def _find_time(turns):
    for turn in turns:
        m = _TIME.search(turn)
        if m:
            return m.group(0)
    return None


def _find_deadline(turns):
    for turn in turns:
        m = _DEADLINE.search(turn)
        if m:
            return m.group(1).strip(" 　在")
    return None


def _find_amount(turns):
    for turn in turns:
        m = _AMT.search(turn)
        if m:
            unit = m.group(3) or "元"
            gap = turn[m.start(1) + len(m.group(1)):m.start(2)]
            return m.group(1) + gap.strip() + m.group(2) + unit
        m = _NUM.search(turn)
        if m:
            return m.group(1) + (m.group(2) or "元")
    return None


def _place(dest, room, base):
    """把基准名、楼层、包厢名或改口目的地拼成一个完整地点。"""
    floor = None
    if dest:
        fm = _FLOOR.search(dest)
        floor = fm.group(1) if fm else None
    if room:
        head = base or ""
        if dest and base is None and room in dest:
            head = dest.replace(room, "")
        seat = (floor or "") + "“" + room + "”包厢"
        return head + seat
    if dest:
        # 只有“二楼/大厅/包厢门口”这类残缺座位描述才沿用草稿里的场地名
        bare = bool(_BARE_SEAT.match(dest)) or len(dest) <= 3
        if base and bare and base not in dest:
            return base + dest
        return dest
    return base


def answer(history, memory):
    if not history or len(history) < 2:
        return None
    users = _users(history)
    if len(users) < 2:
        return None
    last = users[-1]
    if not _REWRITE.search(last) or not _DOC.search(last) or _BLOCK.search(last):
        return None

    draft = users[0]
    dest, room = _find_update(users)
    base = _find_base(users)
    place = _place(dest, room, base)
    if not place or (dest is None and room is None):
        return None

    joined = "".join(users)
    deadline = _find_deadline(users)
    when = _find_time(users)
    amount = _find_amount(users)
    aud = _AUD.search(joined)
    keep = bool(_KEEP.search(last))

    if _FORM.search(joined) or (_FORM.search(draft) and room is None):
        if not deadline:
            return None
        tail = "内" if place.endswith(("箱", "袋", "处", "柜")) else ""
        return (
            1.0,
            f"温馨提示：请您在{deadline}前填好本问卷，并将问卷投入{place}{tail}，感谢您的支持与配合！",
        )

    if not when:
        return None
    head = "各位" + (aud.group(0) if aud else "大家")
    if head == "各位大家":
        head = "各位"
    noun = "聚餐" if re.search(r"聚餐|聚会|聚一聚|饭", joined) else "活动"
    adv = "还是" if keep else ""
    fee = f"，费用{adv}{amount}" if amount else ""
    place_txt = "改在" if (dest or room) else "在"
    return 1.0, f"{head}，{when}{noun}{place_txt}{place}{fee}，大家{when}见！"
