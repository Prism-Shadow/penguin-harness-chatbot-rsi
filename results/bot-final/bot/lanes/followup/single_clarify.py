"""单轮缺项追问：委托对象具体、唯缺关键执行槽位时才追问。

守卫 len(history) == 1；对泛指委托、致谢回述、无问号的记账/备选陈述一律让路（返回 None）。
命中明确结构槽位缺口返回 1.0。
"""
from __future__ import annotations

import re

_HAS_Q = re.compile(r"[?？]")

# 致谢/回述语境：并非新委托，让路。
_THANKS = re.compile(r"谢|多亏|辛苦了|麻烦你昨天|真是帮大忙")

# 泛指委托：宾语是代词或宽泛类别，应先问具体事项，不做规格追问。
_VAGUE = re.compile(r"(?:帮我|帮忙|替我|给我)(?:看看|看下|弄|搞|处理|安排|整)(?:一下|下)?(?:那个|这个|那些|这些|东西|事情|事儿)?(?:[，,。！!？?]|$)")

# 已给出数量的，不再追问份数。
_COUNT_GIVEN = re.compile(r"几份|一式|两份|三份|四份|\d+\s*份|每样一|各一")
_FEE_ASK = re.compile(r"多少钱|收费|怎么收|贵不贵|价格")

# 已给出时间/时段的，不再追问约时间。
_TIME_GIVEN = re.compile(
    r"今天|明天|后天|昨天|前天|周[一二三四五六日天末]|星期[一二三四五六日天]|下周|周末|"
    r"上午|下午|中午|早上|晚上|\d{1,2}\s*点|\d{1,2}\s*号|\d{1,2}\s*日|月底|月初|大后天"
)
# 已给出楼层通行条件的，不再追问电梯。
_PASS_GIVEN = re.compile(r"电梯|楼梯|步梯|楼层|\d+\s*楼|平房|一楼")

_STOP = re.compile(r"^(?:那|这|刚|我|的|把|就|快|还|要|得|已经|马上|赶紧|赶快|都|全|一下|份|套|本|台|张|个|批|堆|双)")


def _core(text):
    """取短语最后一个「的」之后的实体核心，并剥掉前置虚词。"""
    out = text.strip()
    if "的" in out:
        tail = out.split("的")[-1].strip()
        if len(tail) >= 2:
            out = tail
    changed = True
    while changed and len(out) > 2:
        changed = False
        m = _STOP.match(out)
        if m and len(out) - m.end() >= 2:
            out = out[m.end():]
            changed = True
    return out


def _object_after(text):
    """抽取「那套/这份 …」后的具体物件名，遇动词或时间词截断。"""
    m = re.search(r"(?:那|这)(?:套|本|份|个|台|张|批|堆|辆|双|宗|叠)([\u4e00-\u9fa5]{2,12})", text)
    if not m:
        return None
    raw = m.group(1)
    cut = re.split(r"快|就|还|要|得|已经|马上|到期|赶紧|说好|\d|，|,|。", raw)[0]
    return cut if len(cut) >= 2 else None


# ---------------------------------------------------------------- 槽位族

def _print_family(last):
    """打印/复印具体文档：缺份数槽位。"""
    if not re.search(r"打印|打出来|复印|扫描|影印", last):
        return None
    if _COUNT_GIVEN.search(last) or _FEE_ASK.search(last):
        return None
    obj = None
    m = re.search(r"把([^，,。；;！!？?]{2,24}?)(?:赶紧|赶快|快点|马上|立刻|抓紧|都|全|给)?(?:打印|打出来|复印|扫描|影印)", last)
    if m:
        obj = _core(m.group(1))
    if not obj:
        m = re.search(r"(?:帮我|给我|替我|麻烦)(?:把)?([^，,。；;！!？?]{2,24}?)(?:打印|打出来|复印|扫描|影印)", last)
        if m:
            obj = _core(m.group(1))
    if not obj or len(obj) < 2 or re.search(r"什么|啥|东西|一些|几", obj):
        return None
    return (1.0, f"好的马上弄！请问这份{obj}是要打几份呀，按常规的一式两份，还是一式三份？")


def _move_family(last):
    """搬家/搬运具体物件：缺楼层通行（电梯还是楼梯）槽位。"""
    if not re.search(r"搬", last):
        return None
    if _PASS_GIVEN.search(last) or re.search(r"已经搬|搬好了|不用你", last):
        return None
    if not re.search(r"搬家|搬运|师傅|搬那|搬这|搬过去|搬走|搬出|搬入", last):
        return None
    if not _object_after(last) and not re.search(r"师傅|搬过去|搬走", last):
        return None
    return (1.0, "咱们搬出和搬入两边的房子都是有电梯的楼房吗，还是得走楼梯呀？")


def _meet_family(last):
    """约时间一起去办具体事：缺日期时段槽位。"""
    if not re.search(r"约个时间|约时间|约一下|碰头|凑一块|凑齐|一起去|一块儿去|一起过去", last):
        return None
    if _TIME_GIVEN.search(last):
        return None
    if not re.search(r"咱们|咱俩|我们|一起|一块", last):
        return None
    obj = _object_after(last)
    place = re.search(r"从([\u4e00-\u9fa5]{2,8})(?:借|拿|取|买|约|订)", last)
    tail = ""
    if place:
        tail = f"{place.group(1)}"
    if obj:
        tail = (tail + "还" if tail else "") + obj
    if not tail:
        return None
    return (1.0, f"你这周哪天什么时间方便呀，咱们一块儿去{tail}？")


def _return_family(last):
    """归还借物却问归还方式：缺交接方式槽位。"""
    if not re.search(r"还给你|还你|还回|归还|交还|带给你", last):
        return None
    if not re.search(r"怎么|如何|哪种|什么方式|咋给", last):
        return None
    return (1.0, "你是想当面拿给我，还是直接寄快递过来呀？")


# ---------------------------------------------------------------- 入口

def answer(history, memory=None):
    try:
        turns = tuple(history or ())
    except TypeError:
        return None
    # 本插件只负责单轮缺项追问，多轮续问交由本席其他子模块。
    if len(turns) != 1:
        return None
    last = str(turns[0] or "").strip()
    if len(last) < 4 or _THANKS.search(last) or _VAGUE.search(last):
        return None
    if not re.search(r"帮我|帮忙|替我|给我|麻烦|把|咱们|咱俩|师傅|赶紧|马上|要", last):
        return None

    for family in (_print_family, _move_family, _meet_family, _return_family):
        try:
            hit = family(last)
        except Exception:
            hit = None
        if hit:
            return hit
    return None
