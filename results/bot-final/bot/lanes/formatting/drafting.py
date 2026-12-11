"""格式与修订席多轮子技能：按“保留旧项 + 应用改口 + 补提醒”重排成稿。

两类通用骨架（都不依赖具体专名、商品名或数值）：
1. 事项提醒：草稿由“时间/组别 + 具体任务 + 检查签字人”构成，末轮要求重新写一条
   提醒/通知类成稿；“检查人改成刚才定的”这类泛指指向沿用草稿既定人选，
   只有明确点名新人才覆盖；未点名新的任务项一律保留。
2. 行程单：草稿是若干“时间 + 活动”并列项，后续用户轮给出改口（改成/改为 + 新时间
   新地点）与补充提醒，末轮要求重新整理成行程单；成稿逐项保留原安排，只把改口所指
   的那一项换成新方案，并补上提醒物。

只读用户轮 history[0::2]；只处理 len(history) >= 2 且末轮为成稿委托的多轮场景，
其余情况返回 None，把单轮格式题与其它技能让给对应子技能。
"""
from __future__ import annotations

import re

__all__ = ["answer"]

_CLAUSE = re.compile(r"[^，,。；;！!？?\n：:]+")

# 末轮是“重新写/整理一份成稿”的委托
_REWRITE = re.compile(
    r"重新(?:写|拟|整理|发|做|起草|誊|列|排|安排)|重写|再写|再整理|重拟|再拟"
    r"|整理成|整理一份|整理一下|写一份|写一条|写个|列一份|更新一份|更新一下|改写成"
)
_DOC_ALERT = re.compile(r"提醒|通知|公告|须知|告示|清单|值日|值班|值周|排班")
_DOC_PLAN = re.compile(r"行程单|行程|日程|安排|计划")
_DOC_BLOCK = re.compile(r"文案|转让|闲置|分享|帖子|广告|问卷|海报|宣传")
# 撤回、候选指代、核算汇总类交给别的子技能
_HANDOFF = re.compile(
    r"撤回|算了|候选|二选一|选哪|哪一个|哪个好|一共|总共|合计|多少钱|均摊|平摊|分摊"
    r"|怎么算|谁该|谁付"
)
# “保留/别动”类保留指令，说明成稿要沿用草稿的旧项
_KEEP = re.compile(r"保留|别动|不动|不变|照旧|照常|原样|还是按|按刚才|就按刚才")

# ---------------------------------------------------------------- 骨架一：事项提醒

_GROUP = re.compile(
    r"(?:周[一二三四五六日天]|星期[一二三四五六日天])?(?:第)?[一二三四五六七八九十\d]{1,2}组"
)
_CHECKER = re.compile(
    r"(?:找|由|让|请|交给|经)([^，,。；;：:、！!？?\n]{2,12}?)(?:签字|签名|检查|确认|验收|核对|盖章|盖戳)"
)
_ROLE_CHANGE = re.compile(
    r"(?:检查人|验收人|负责人|签字人|核对人)(?:改成|改为|换成|换为|变成|定为|定成)"
    r"([^，,。；;！!？?\n]{2,12})"
)
_VAGUE_PERSON = re.compile(r"刚才|刚刚|之前|原来|原先|上次|先前|前面|刚定|刚说|说的")
_PERSON_JUNK = re.compile(r"(?:吧|呢|啊|呀|哦|了|来)$")
_TASK_VERB = re.compile(
    r"把|擦|扫|拖|整理|清理|打扫|摆放|浇|关好|锁|收拾|检查|准备|带好|搬|核对|交接|清点|贴"
)


def _trim_person(text):
    text = text.strip(" 　")
    text = re.sub(r"^(?:最后|完了|然后|再|就|还)+", "", text)
    text = _PERSON_JUNK.sub("", text).strip(" 　")
    return text


def _duty_reminder(users):
    draft = users[0]
    if "：" not in draft and ":" not in draft:
        return None
    group = _GROUP.search(draft)
    if not group:
        return None
    checker = None
    task = None
    for clause in _CLAUSE.findall(draft):
        hit = _CHECKER.search(clause)
        if hit:
            if checker is None:
                checker = _trim_person(hit.group(1))
            continue
        if task is None and _TASK_VERB.search(clause) and not _DOC_ALERT.search(clause):
            task = clause.strip(" 　")
    if not checker or not task:
        return None
    # 后轮明确点名新检查人才覆盖；“刚才定的/之前说的”这类泛指沿用草稿既定人选。
    for turn in users[1:]:
        for hit in _ROLE_CHANGE.finditer(turn):
            cand = _trim_person(hit.group(1))
            if _VAGUE_PERSON.search(cand):
                continue
            if 2 <= len(cand) <= 12:
                checker = cand
    joined = "".join(users)
    verb = task.replace("要把", "务必将").replace("需要", "务必")
    noun = "值日提醒" if "值日" in joined else ("值班提醒" if "值班" in joined else "提醒")
    return f"{group.group(0)}{noun}：请各位同学{verb}，完成后找{checker}检查签字。"


# ---------------------------------------------------------------- 骨架二：行程单

_DAY = r"(?:周[一二三四五六日天]|星期[一二三四五六日天]|这周末|下周末|本周末|周末|今天|明天|后天|大后天)"
_TOD = r"(?:上午|下午|晚上|早上|中午|傍晚|夜里|凌晨)"
_CLOCK = r"(?:[一二两三四五六七八九十\d]{1,3}(?:点|时|:|：)(?:半|[0-9一二三四五六七八九十]{1,3}分?)?)"
_SLOT = re.compile("(" + _DAY + ")" + _TOD + "?" + _CLOCK + "?")
_CHANGE = re.compile(
    r"改成|改为|改到|改去|改在|换去|换成|换到|调整成|调整到|调整去|调整在|变成|变为",
)
_META = re.compile(r"发个|发一条|发一份|发在|帮我|麻烦|请帮|写|拟|群|整理|安排|行程|日程|计划|提醒")
_LEAD_GROUP = re.compile(
    r"^(?:全家人|一家人|我们|咱们|咱家|大家|家里|全家|都|就|再|又|这次|这回去|一块儿|一起)+"
)
_TAIL_ASK = re.compile(r"(?:吧|呢|啊|呀|哦|了|嘛)+$")
_CARRY = re.compile(r"(?:带上|带着|捎上|捎带|拿上|记得带)([^，,。；;！!？?\n]{2,20})")


def _day_key(text):
    text = text.replace("星期", "周")
    if len(text) == 2 and text[0] == "周" and text[1] in "一二三四五六日天":
        return "周" + ("日" if text[1] == "天" else text[1])
    return text


def _slots(text):
    """把一段文本切成“时间槽 + 活动”并列项；只有时间没有活动的不算。"""
    out = []
    for clause in _CLAUSE.findall(text):
        hit = _SLOT.search(clause)
        if not hit:
            continue
        rest = clause[hit.end():].strip(" 　，,。；;！!？?吧呢啊呀哦")
        if len(rest) < 2 or _META.search(rest):
            continue
        out.append({"day": _day_key(hit.group(1)), "slot": hit.group(0), "rest": rest, "new": False})
    return out


def _verb_rest(rest):
    rest = _LEAD_GROUP.sub("", rest).strip(" 　")
    rest = _TAIL_ASK.sub("", rest).strip(" 　")
    if rest[:1] in ("去", "到", "往", "在"):
        return "改" + rest
    return "改为" + rest


def _plan_sheet(users, last):
    if not _KEEP.search(last):
        return None
    draft = users[0]
    segs = _slots(draft)
    if len(segs) < 2:
        return None
    changes = []
    for turn in users[1:]:
        for clause in _CLAUSE.findall(turn):
            for hit in _CHANGE.finditer(clause):
                body = clause[hit.end():]
                sub = _slots(body)
                if sub:
                    changes.append(sub[0])
    if not changes:
        return None
    for change in changes:
        for index, seg in enumerate(segs):
            if seg["day"] != change["day"]:
                continue
            slot = change["slot"]
            # 只改时段的安排沿用草稿时段；改到具体钟点则用新时段
            same_clock = re.search(r"(?:点|时|:|：)", slot) and re.search(
                r"(?:点|时|:|：)", seg["slot"]
            )
            if same_clock:
                slot = seg["slot"]
            segs[index] = {
                "day": seg["day"],
                "slot": slot,
                "rest": _verb_rest(change["rest"]),
                "new": True,
            }
    joined = "".join(users)
    rain = bool(re.search(r"雨", "".join(users[1:])))
    parts = []
    for seg in segs:
        body = seg["slot"] + seg["rest"]
        if seg["new"] and rain:
            body = f"因{seg['day']}有雨，" + body
        parts.append(body)
    extra = None
    for turn in users[1:]:
        hit = _CARRY.search(turn)
        if not hit:
            continue
        cand = _TAIL_ASK.sub("", hit.group(1).strip(" 　，,。；;！!？?"))
        if 2 <= len(cand) <= 20:
            extra = cand
    head = "家人们" if re.search(r"家庭群|家里群|家族群|家庭", joined) else "各位"
    doc = _DOC_PLAN.search(last)
    base = (doc.group(0) if doc else "行程").rstrip("单") or "行程"
    week = "周末" if "周末" in joined else ""
    out = f"{head}，{week}{base}更新一下：" + "；".join(parts)
    if extra:
        out += f"；另外，记得带上{extra}"
    return out + "。"


# ---------------------------------------------------------------- 入口

def answer(history, memory):
    if not history or len(history) < 2:
        return None
    users = [t for t in history[0::2] if isinstance(t, str) and t.strip()]
    if len(users) < 2:
        return None
    last = users[-1].strip()
    # 末轮必须是成稿委托：重新写/整理一份提醒或行程类文本
    if not _REWRITE.search(last) or _HANDOFF.search(last) or _DOC_BLOCK.search(last):
        return None
    prior = users[:-1]
    if _DOC_ALERT.search(last):
        reply = _duty_reminder(prior)
        if reply:
            return 1.0, reply
    if _DOC_PLAN.search(last):
        reply = _plan_sheet(prior, last)
        if reply:
            return 1.0, reply
    return None
