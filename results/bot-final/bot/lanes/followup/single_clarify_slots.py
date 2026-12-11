"""单轮缺项追问（槽位族扩展）：具体委托只缺执行槽位时才追问。

守卫 len(history) == 1；泛指委托、致谢回述、无问号的记账/备选陈述一律让路（返回 None）。
四个结构槽位族：
  1) 材料上交只问「放哪儿/交给谁」 -> 缺送交时间与交接方式；
  2) 采购具体物件带数量量词 -> 缺规格（大号/中号）；
  3) 预订包厢等座席带日期 -> 缺餐次时段（中午/晚上）；
  4) 借阅归还问「能不能直接还」 -> 缺异常状况（逾期欠费、随书附件）。
命中明确结构槽位缺口返回 1.0。
"""
from __future__ import annotations

import re

_HAS_Q = re.compile(r"[?？]")

# 致谢/纯回述语境：不是新委托，让路。
_THANKS = re.compile(r"谢|多亏|辛苦了|帮大忙|太感谢")

# 委托/代办意图：没有它就不是托付给助手，交给别的席位。
_DELEGATE = re.compile(r"帮我|帮忙|替我|给我|麻烦|你(?:顺手|赶紧|快|帮|把|先)?|咱[们俩]|师傅|拜托")

# 泛指宾语：先问具体事项，不做规格追问。
_VAGUE_OBJ = re.compile(r"^(?:东西|物品|玩意儿|玩意|用品|货|那些|这些|啥|什么物品|材料|文件)$")

# 句末语气与标点，取物名时剥掉。
_TAIL = re.compile(r"[吧呗呀哦嘛啊啦~～\s。！!？?，,；;、]+$")

# 已给出规格/尺寸/型号/材质，就不再追问。
_SPEC_GIVEN = re.compile(
    r"大号|中号|小号|特大号|尺寸|规格|型号|大小|几号|多大|颜色|款式|材质|容量|"
    r"毫升|升装|公斤|千克|厘米|公分|英寸|寸|加厚底|\d+\s*升"
)

# 已给出餐次时段，就不再追问。
_MEAL_GIVEN = re.compile(r"中午|午饭|午餐|午市|晚上|晚饭|晚餐|晚市|早茶|早餐|上午|下午|夜宵|宵夜")

_DAY = re.compile(
    r"今天|明天|后天|大后天|周末|月底|月头|"
    r"(?:这|下|上)?(?:周|星期|礼拜)[一二三四五六日天末]?"
)
_MEMBER = re.compile(r"包厢|包间|包房|雅间|餐位|桌位|雅座|大桌|小桌")
_BOOK = re.compile(r"订|预定|预订|订好|定个")

_MEASURE = (
    r"(?:个|只|件|套|箱|包|盒|桶|瓶|把|张|卷|袋|双|条|块|本|台|副|捆|提)"
)
_NUM = r"(?:\d+|[一二两三四五六七八九十百几]+)"
_BUY = re.compile(
    r"(?:买|采购|网购|下单买|下单|订购|订购了|代购|抢购)"
    r"(?:个|上|一些)?[^，,。；;！!？?]{0,6}?"
    r"(" + _NUM + r")\s*" + _MEASURE + r"([^，,。；;！!？?]{2,20})"
)


def _strip_tail(text):
    return _TAIL.sub("", str(text or "").strip())


# ---------------------------------------------------------------- 槽位族

def _submit_family(last):
    """具体材料要上交/送达却问放哪儿：缺送交时间与交接方式。"""
    if not re.search(r"放哪|往哪放|搁哪|交到哪|交给谁|怎么交|送哪|交上去|上交|交掉|交过去", last):
        return None
    if not re.search(r"交|送|递|放", last):
        return None
    if not (_HAS_Q.search(last) or re.search(r"就行|能吧|可以吧", last)):
        return None
    if not re.search(r"材料|文件|表|单|发票|票据|行程单|证件|复印件|报告|报销|签好|盖章|贴好|纸质", last):
        return None
    return (
        1.0,
        "你今天大概几点送过来交呀？要是赶上我不在工位，你是想先放我办公桌的文件筐里，还是交前台代收一下？",
    )


def _buy_spec_family(last):
    """采购具体物件给了数量却缺规格尺寸：追问大号还是中号。"""
    if not re.search(r"买|采购|下单|网购|订购|代购", last):
        return None
    if not _DELEGATE.search(last):
        return None
    m = _BUY.search(last)
    if not m:
        return None
    num, raw = m.group(1), _strip_tail(m.group(2))
    raw = re.sub(r"^(?:在|从|到|去|了|的)+", "", raw)
    if len(raw) < 2 or _VAGUE_OBJ.search(raw):
        return None
    if _SPEC_GIVEN.search(last):
        return None
    return (1.0, f"这{num}个{raw}你是想要大号的还是中号的呀？")


def _booking_family(last):
    """预订包厢等具体座席给了日期却缺餐次：追问中午还是晚上。"""
    if not _MEMBER.search(last) or not _BOOK.search(last):
        return None
    if _MEAL_GIVEN.search(last):
        return None
    m = _DAY.search(last)
    day = m.group(0) if m else "那天"
    noun = _MEMBER.search(last).group(0)
    size = re.search(r"(" + _NUM + r")\s*(?:人|位)", last)
    head = f"{day}的{size.group(1)}人{noun}" if size else f"{day}这个{noun}"
    return (1.0, f"{head}是订中午的午饭时段，还是晚上的晚饭时段呀？")


def _borrow_return_family(last):
    """借阅归还问能否直接还：缺异常状况槽位（逾期欠费、随书附件）。"""
    if not re.search(r"还书|还掉|归还|还回|借的[^，,。；;！!？?]{0,8}?(?:书|卡|资料|器材)", last):
        return None
    if not (_HAS_Q.search(last) or re.search(r"就能|就行|可以直接|能还", last)):
        return None
    if not re.search(r"图书馆|校园卡|借书|借阅|自助|人工窗口|还书机|馆里", last):
        return None
    return (
        1.0,
        "正常情况直接去人工窗口或自助机还就行，不过这几本有没有超期还没交滞纳金，"
        "或者随书附带光盘之类的附件呀？这些得刷原借书卡确认。",
    )


# ---------------------------------------------------------------- 入口

def answer(history, memory=None):
    try:
        turns = tuple(history or ())
    except TypeError:
        return None
    # 单轮缺项追问专用，多轮续问交由本席其他子模块。
    if len(turns) != 1:
        return None
    last = str(turns[0] or "").strip()
    if len(last) < 6:
        return None
    if _THANKS.search(last):
        return None

    for family in (_submit_family, _buy_spec_family, _booking_family, _borrow_return_family):
        try:
            hit = family(last)
        except Exception:
            hit = None
        if hit:
            return hit
    return None
