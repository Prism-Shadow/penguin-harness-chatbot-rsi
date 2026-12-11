"""多轮约束筛选：末轮列出并列候选方案时，用前文累积的硬约束筛出唯一选项。

只遍历用户轮（history[0::2]）：参数、改口与候选方案都只在用户发言里抽取，
助手回复里的数字不会被重复累加。命中明确结构规则返回 1.0，否则 None 让路。
"""
from __future__ import annotations

import re

_CLAUSE_RE = re.compile(r"[，,。；;：:！!？?\n]+")

_DIM_UNIT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(米|厘米|公分|cm|CM)")
_PAIR_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(米|厘米|公分|cm|CM)?\s*[×xX*乘]\s*(\d+(?:\.\d+)?)\s*(米|厘米|公分|cm|CM)?"
)
_PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块钱|块)")
_UNIT_CM = {"米": 100.0, "厘米": 1.0, "公分": 1.0, "cm": 1.0, "CM": 1.0}

# 末轮须是明确提问句，且明确在并列候选里做单选。
_PICK_ASK_RE = re.compile(r"哪个|哪一个|哪一款|哪款|哪一件|哪一样|哪样|选哪|拿哪|买哪|挑哪|该拿|该选|拿什么")
_QUESTION_RE = re.compile(r"[?？]|哪个|哪一|哪款|哪样|吗|呢|怎么|如何")

_CANCEL_SIZE = re.compile(
    r"(?:尺寸|大小|规格)(?:无所谓|不限|随便|都行|都可以|没关系|不重要)|不限尺寸|不看尺寸"
)
_CANCEL_PRICE = re.compile(
    r"(?:价格|价钱|预算|花费|费用)(?:无所谓|不限|随便|都行|都可以|没关系|不重要)|预算不限"
)

_SOFT_RE = re.compile(r"\d|(?:色|木|涂层|机洗|把手|形状)")


def _cm(value, unit):
    return value * _UNIT_CM.get(unit or "厘米", 1.0)


def _clauses(text):
    return [part.strip() for part in _CLAUSE_RE.split(str(text)) if part.strip()]


def _candidate(text):
    """从一条候选方案里抽取形状、把手、防水、机洗、尺寸、价格等硬属性。"""
    dims = [_cm(float(m.group(1)), m.group(2)) for m in _DIM_UNIT_RE.finditer(text)]
    price = None
    m = _PRICE_RE.search(text)
    if m:
        price = float(m.group(1))
    if re.search(r"无把手|不带把手|没有把手", text):
        handles = False
    elif re.search(r"双耳|把手", text):
        handles = True
    else:
        handles = None
    if re.search(r"圆形|圆的|圆盘", text):
        shape = "round"
    elif re.search(r"长方|方形|方的|长条", text):
        shape = "rect"
    else:
        shape = None
    if re.search(r"没防水|无防水|不防水|没有防水", text):
        waterproof = False
    elif "防水" in text:
        waterproof = True
    else:
        waterproof = None
    if re.search(r"不可机洗|不能机洗|不机洗", text):
        wash = False
    elif "机洗" in text:
        wash = True
    else:
        wash = None
    return {
        "text": text,
        "dims": dims,
        "length": max(dims) if dims else None,
        "price": price,
        "handles": handles,
        "shape": shape,
        "waterproof": waterproof,
        "wash": wash,
    }


def _candidates(last):
    """末轮冒号后的并列候选清单：至少两条、每条都带具体数值，才当作候选方案。"""
    cut = max(last.rfind("："), last.rfind(":"))
    region = last[cut + 1:] if cut >= 0 else last
    parts = []
    for raw in re.split(r"[；;、，,。\n]+", region):
        part = raw.strip(" 　.。！!？?")
        if len(part) < 4 or not re.search(r"\d", part):
            continue
        if _QUESTION_RE.search(part):
            continue
        if not _SOFT_RE.search(part):
            continue
        parts.append(part)
    return parts


def _state(turns):
    """按用户轮的先后顺序累积约束，后轮的同名要求覆盖前轮。"""
    st = {
        "price_max": None,
        "length_min": None,
        "length_max": None,
        "dim_min": None,
        "handles": None,
        "shape": None,
        "waterproof": None,
        "wash": None,
    }
    for turn in turns:
        for cl in _clauses(turn):
            if _CANCEL_SIZE.search(cl):
                st["length_min"] = None
                st["length_max"] = None
                st["dim_min"] = None
                continue
            if _CANCEL_PRICE.search(cl):
                st["price_max"] = None
                continue
            # 价格上限：预算/价格 + 数值 + 以内、不超过、最多等封顶语
            if re.search(r"预算|价格|价钱|花费|费用|成本|不超过|控制在|最多", cl) and re.search(
                r"以内|以下|之内|不超过|最多|上限|控制", cl
            ):
                nums = [float(m.group(1)) for m in _PRICE_RE.finditer(cl)]
                if nums:
                    st["price_max"] = max(nums)
            # 长度上下限：区分「不超过」与「超过」
            if "长度" in cl or "长" in cl and re.search(r"厘米|公分|米", cl):
                units = [m.group(1) for m in _DIM_UNIT_RE.finditer(cl)]
                if units:
                    value = float(units[0])
                    unit = _DIM_UNIT_RE.search(cl).group(2)
                    length_cm = _cm(value, unit)
                    if re.search(r"不超过|不能超过|不得超过|别超过|小于|少于|最多|以内", cl):
                        st["length_max"] = length_cm
                    elif re.search(r"超过|大于|长于|至少", cl):
                        st["length_min"] = length_cm
            # 双维度下限：至少 2 米乘 2 米
            pair = _PAIR_RE.search(cl)
            if pair and re.search(r"至少|最小|不小于|不能小于|得够大|够大", cl):
                a_unit = pair.group(2) or "厘米"
                b_unit = pair.group(4) or a_unit
                dims = [_cm(float(pair.group(1)), a_unit), _cm(float(pair.group(3)), b_unit)]
                st["dim_min"] = min(dims)
            # 把手、形状、防水、机洗：只收正向要求，排除否定与吐槽从句
            negative = re.search(r"无把手|不要把手|不用把手|不带把手", cl)
            if negative:
                st["handles"] = False
            elif re.search(r"把手|双耳", cl) and re.search(r"必须|要|带|得", cl):
                st["handles"] = True
            if re.search(r"长方|方形|方的|长条", cl):
                st["shape"] = "rect"
            elif re.search(r"圆形|圆的", cl) and not re.search(
                r"容易|晃|不稳|不好|不要|不喜|嫌|别|担心", cl
            ):
                st["shape"] = "round"
            if re.search(r"防水", cl) and re.search(r"必须|要|带|得|需要", cl) and not re.search(
                r"没防水|无防水|不防水|没有防水", cl
            ):
                st["waterproof"] = True
            if re.search(r"机洗", cl) and not re.search(r"不可机洗|不能机洗|不机洗", cl):
                st["wash"] = True
    return st


def _fits(cand, st):
    if st["price_max"] is not None and cand["price"] is not None:
        if cand["price"] > st["price_max"] + 1e-9:
            return False
    length = cand["length"]
    if length is not None:
        if st["length_max"] is not None and length > st["length_max"] + 1e-9:
            return False
        if st["length_min"] is not None and length < st["length_min"] - 1e-9:
            return False
        if st["dim_min"] is not None and cand["dims"]:
            if min(cand["dims"]) < st["dim_min"] - 1e-9:
                return False
    for key in ("handles", "shape", "waterproof", "wash"):
        want = st[key]
        if want is None:
            continue
        if cand[key] != want:
            return False
    return True


def _overlap(text, spans):
    """候选文本与前文偏好从句的字面重叠，只用于多条幸存时的取舍。"""
    best = 0
    for i in range(len(text)):
        for size in (2, 3, 4):
            token = text[i:i + size]
            if len(token) < size:
                continue
            if token in spans:
                best = max(best, size)
    return best


def _preference_spans(turns):
    spans = []
    for turn in turns:
        for cl in _clauses(turn):
            if re.search(r"要|选|必须|改成|改主意|得|配|喜欢|挑", cl):
                spans.append(cl)
    return " ｜ ".join(spans)


def _describe(text):
    m = re.match(r"^(第?[一二三四五六七八九1-9][号款种项件个]?)(?:是|为|:|：)(.+)$", text)
    if m:
        return f"{m.group(1)}：{m.group(2)}"
    return text


def answer(history, memory=None):
    try:
        turns = tuple(history or ())
    except TypeError:
        return None
    if len(turns) < 2:
        return None
    users = [str(t) for t in turns[0::2]]
    if not users:
        return None
    last = users[-1]
    if not _PICK_ASK_RE.search(last):
        return None
    cands = _candidates(last)
    if len(cands) < 2:
        return None
    parsed = [_candidate(text) for text in cands]
    # 候选本身必须携带有辨识度的属性，避免把普通列举问句当成选型题
    if sum(1 for c in parsed if c["dims"] or c["price"] is not None) < 2:
        return None
    if not any(c["handles"] is not None or c["shape"] or c["waterproof"] is not None for c in parsed):
        return None

    cut = max(last.rfind("："), last.rfind(":"))
    prefer_turns = list(users[:-1])
    if cut > 0:
        prefer_turns.append(last[:cut])
    st = _state(prefer_turns)
    if all(v is None for v in st.values()):
        return None

    alive = [c for c in parsed if _fits(c, st)]
    if not alive:
        return None
    if len(alive) > 1:
        spans = _preference_spans(users[:-1])
        scored = [(_overlap(c["text"], spans), i) for i, c in enumerate(alive)]
        best = max(scored)
        if sum(1 for score, _ in scored if score == best[0]) != 1 or best[0] < 2:
            return None
        alive = [alive[best[1]]]
    return 1.0, f"建议拿{_describe(alive[0]['text'])}。"
