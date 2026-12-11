"""修订席多轮子技能：把改口/替换后的最新赠品等槽位落回成稿（闲置转让、群内分享文案）。

只用标准库正则：从用户轮 history[0::2] 抽主物品、价格、自提地点、时间、卖点与最新赠品，
按“转让 / 免费分享”两种常见文案骨架成稿；缺关键槽位或末轮不是成稿委托时放弃作答。
"""
from __future__ import annotations

import re

__all__ = ["answer"]

_CLAUSE = re.compile(r"[^，,。；;！!？?\n]+")

# 末轮是“重新写一段文案”这类成稿委托
_ASK = re.compile(r"写|拟|起草|重写|改写|整理成|文案|稿子|稿|发一段|发一条|发个|挂在|发布")
# 末轮属于改口撤回 / 筛选指代 / 核算汇总时让路
_BLOCK = re.compile(
    r"撤回|算了|不送了|取消|不要了|候选|二选一|选哪|哪一个|还是(?:按|选|要|用|送)"
    r"|放弃|一共|总共|合计|多少钱|均摊|平摊|分摊"
)

_SELL_VERB = re.compile(
    r"出掉|出手|出让|转让|转掉|转卖|卖掉|转给|清掉|处理掉|分享|赠送|发个|发一条|发|卖|转"
)
_ITEM_TAIL = re.compile(r"(?:的)?(?:分享帖|转让帖|帖子|的文案|文案|广告|信息|通知|分享会|认领帖)$")
_BAD_ITEM = re.compile(r"账|邮寄|语气|提醒|快递费|自提")

_NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(元|块钱|块)")

_TIME = re.compile(
    r"(?:这周[一二三四五六日天]|本周[一二三四五六日天]|下周[一二三四五六日天]|周[一二三四五六日天]"
    r"|周末|这周|本周|下周|今天|明天|后天|大后天)(?:上午|下午|晚上|早上|中午|傍晚)?"
    r"|上午|下午|晚上|早上|中午|傍晚"
)

_GIFT_CUE = re.compile(r"改送|改赠|改成送|改为送|换送|换成|替换成|改换成")
_GIFT_FOUND = re.compile(r"(?:找到|翻出|翻到|翻出来|取出|掏出|拿出|拿了|摸出)([^，,。；;！!？?\n]{1,20})")
_GIFT_DEAD = re.compile(r"用光|光了|没了|丢了|拿走|用了|不送|取消")
_GIFT_LEAD = re.compile(r"^(?:就|再|先|另外|其中|这个|那个)+")

_LEAD_IN = re.compile(
    r"(?:顺便|另外|还有|再补充|补充一下|顺带|提一嘴|提一句|提一下|值得一提的是|对了|再提一句|再说一句|还有一点)"
)
_BAD_POINT = re.compile(r"快递|邮寄|当面|转账|语气|口吻|提醒|记得|称呼|别|不要|验货")

_PICKUP_PREFIX = re.compile(r"^(?:买家|卖家|顾客|大家|对方|你|我们|我|都|就|会|要|可以|请|直接)+")
_PICKUP_AT = re.compile(r"(?:在|到|去|于)([^在到去于]{1,16})$")
_PER = re.compile(r"每(盆|份|人|件|个|袋|箱|台|只|套)")
_BAG = re.compile(r"带个袋子|带袋子|带一个袋子|自带袋|拿个袋|带个环保袋|带袋")
_TONE = re.compile(r"随和|亲切|热情|轻松|活泼|自然|接地气|软一点|温柔")
_NO_SHIP = re.compile(r"不寄|不邮|不发快递|不走快递|不包邮")
_IN_PERSON = re.compile(r"当面|验货|转账|现场|亲自")


def _users(history):
    return [t for t in history[0::2] if isinstance(t, str) and t.strip()]


def _clean_item(text):
    text = _CLAUSE.findall(text)[0] if _CLAUSE.findall(text) else text
    text = re.sub(r"^(?:掉|了|出|走)+", "", text.strip())
    text = re.sub(r"(?:吧|呢|啊|呀|哦|了)$", "", text).strip()
    text = _ITEM_TAIL.sub("", text).strip(" 　")
    return text


def _find_item(turns):
    for turn in turns:
        for clause in _CLAUSE.findall(turn):
            m = _SELL_VERB.search(clause)
            if not m:
                continue
            tail = _clean_item(clause[m.end():])
            if 2 <= len(tail) <= 24 and not _BAD_ITEM.search(tail):
                return tail
    for turn in turns:
        m = re.search(
            r"(?:一|两|二|三|几|\d+)\s*(?:盏|台|辆|只|件|套|把|包|盒|袋|盆|箱|张|条|本|个)"
            r"[^，,。；;！!？?\n]{1,16}",
            turn,
        )
        if m:
            cand = m.group(0).strip()
            if not _BAD_ITEM.search(cand) and not _SELL_VERB.search(cand):
                return cand
    return None


def _find_price(turns):
    for turn in turns:
        m = _NUM.search(turn)
        if m:
            return m.group(1) + m.group(2)
    return None


def _find_place(turns):
    place = None
    for turn in turns:
        for clause in _CLAUSE.findall(turn):
            idx = clause.find("自提")
            if idx <= 0:
                continue
            pre = clause[:idx]
            pre = _PICKUP_PREFIX.sub("", pre).strip(" 　")
            m = _PICKUP_AT.search(pre)
            if m:
                pre = m.group(1)
            pre = pre.strip(" 　的")
            if 1 <= len(pre) <= 16:
                place = pre
    return place


def _find_time(turns):
    for turn in turns:
        m = _TIME.search(turn)
        if m:
            return m.group(0)
    return None


def _find_gift(turns):
    gift = None
    for turn in turns:
        if not _GIFT_CUE.search(turn):
            continue
        clauses = _CLAUSE.findall(turn)
        found = None
        for clause in clauses:
            fm = _GIFT_FOUND.search(clause)
            if not fm:
                continue
            if _GIFT_DEAD.search(clause):
                continue
            cand = _GIFT_LEAD.sub("", fm.group(1)).strip(" 　的")
            cand = re.sub(r"(?:吧|呢|啊|呀|哦|了)$", "", cand).strip()
            if 2 <= len(cand) <= 20:
                found = cand
                break
        tail = None
        for clause in clauses:
            cm = _GIFT_CUE.search(clause)
            if not cm:
                continue
            cand = _GIFT_LEAD.sub("", clause[cm.end():]).strip(" 　，,。")
            cand = re.sub(r"(?:吧|呢|啊|呀|哦|了)$", "", cand).strip()
            if len(cand) >= 2:
                tail = cand
        gift = found or tail or gift
    return gift


def _find_point(turns):
    for turn in turns:
        m = _LEAD_IN.search(turn)
        if not m:
            continue
        rest = turn[m.end():].lstrip("，, ：:的").strip("。！!？? ")
        if rest and not _BAD_POINT.search(rest) and len(rest) <= 40:
            return rest
    return None


def _compose(item, price, place, when, gift, point, per, bag, tone, no_ship, in_person, texts):
    aud = "大家好"
    joined = "".join(texts)
    if "花友" in joined:
        aud = "花友们好"
    elif re.search(r"闲置|邻居|业主|小区|群", joined):
        aud = "邻居们好"
    end = "哦！" if tone else "！"
    share = price is None
    if share:
        out = aud + "！"
        lead = ""
        if when and place:
            lead = f"{when}在{place}"
        elif when:
            lead = when
        elif place:
            lead = f"在{place}"
        out += lead + "免费分享" + item
        if gift:
            out += f"，{per}还附送{gift}"
        if bag:
            out += "，记得顺手带个袋子来装"
        out += "，欢迎来领" + ("呀！" if tone else "哦！")
        return out
    out = f"{aud}，家里整理出{item}"
    if point:
        out += "，" + point.replace("，", "、").replace(",", "、")
    out += f"，{price}转给需要的朋友"
    if gift:
        out += f"，再附送{gift}"
    out += "。"
    if place or no_ship or in_person:
        core = "仅支持"
        if place:
            core += place
        if in_person:
            core += "当面验货"
        core += "自提"
        if no_ship:
            core += "，不寄快递"
        out += core + end
    return out


def answer(history, memory):
    if not history or len(history) < 2:
        return None
    users = _users(history)
    if len(users) < 2:
        return None
    last = users[-1]
    if not _ASK.search(last) or _BLOCK.search(last):
        return None
    prior = users[:-1]
    item = _find_item(prior)
    gift = _find_gift(prior)
    if not item or not gift:
        return None
    price = _find_price(prior)
    texts = "".join(prior)
    if price is None and not re.search(r"免费|分享|认领|领取|赠送|送", texts):
        return None
    place = _find_place(prior)
    when = _find_time(prior)
    point = _find_point(prior)
    m = _PER.search(texts)
    per = "每" + m.group(1) if m else "每份"
    tone = bool(_TONE.search(texts))
    bag = bool(_BAG.search(texts))
    no_ship = bool(_NO_SHIP.search(texts))
    in_person = bool(_IN_PERSON.search(texts))
    reply = _compose(
        item, price, place, when, gift, point, per, bag, tone, no_ship, in_person, prior
    )
    if not reply:
        return None
    return 1.0, reply
