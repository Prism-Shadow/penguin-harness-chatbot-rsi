"""格式席单轮子技能：把“字段条目列表”按指令筛选、排序、倒装、套模板，再用指定分隔符连接。

只处理单轮（len(history) == 1）且末句带明确格式要求的委托：条目本身是「名称+括号附属信息」
或「字段-字段」的短条目，指令给出排序方向、标记筛选或“改写成某模板”，并给出分隔符。
去重类委托交给 bot/formatting.py，本模块直接放弃。
"""
from __future__ import annotations

import re

__all__ = ["answer"]

# ---------------------------------------------------------------- 词表与正则

_DEDUPE = re.compile(r"去重|去重复|排重|去冗余|唯一化|重复")
_LIST_SPLIT = re.compile(r"[、，,;；\n\r]+")
_DASH = re.compile(r"[-－–—]+")
_PAREN = re.compile(r"[（(]([^（）()]{1,20})[）)]")
_COLON = re.compile(r"[：:]")
_QUOTED = re.compile(r"[“「『]([^”」』]{1,40})[”」』]")
_TRIM = " \u3000\"'“”‘’《》〈〉【】[]「」『』"

NAME_WORDS = (
    "姓名", "人名", "名字", "名称", "书名", "歌名", "站名", "店名",
    "菜名", "物品", "标题", "项目", "城市", "单位",
)
NUM_WORDS = (
    "分机号", "工号", "编号", "序号", "号码", "尾号", "房号", "学号",
    "手机号", "电话", "价格", "数量", "数字", "年龄", "分数", "成绩", "人数",
)
OTHER_WORDS = (
    "作者", "歌手", "任务", "内容", "备注", "部门", "时间", "地点", "产地", "型号",
)
_PH = tuple(sorted(set(NAME_WORDS + NUM_WORDS + OTHER_WORDS), key=len, reverse=True))

_SEP_WORDS = (
    ("英文逗号", ","), ("半角逗号", ","), ("英文的逗号", ","),
    ("中文逗号", "，"), ("全角逗号", "，"),
    ("英文分号", ";"), ("半角分号", ";"),
    ("中文分号", "；"), ("全角分号", "；"),
    ("顿号", "、"), ("竖线", "|"), ("竖杠", "|"), ("管道符", "|"),
    ("斜杠", "/"), ("斜线", "/"), ("加号", "+"), ("省略号", "……"),
    ("制表符", "\t"), ("换行", "\n"), ("回车", "\n"), ("另起一行", "\n"),
    ("空格", " "), ("逗号", "，"), ("分号", "；"),
)
_SEP_RE = re.compile(
    "|".join(re.escape(w) for w, _ in sorted(_SEP_WORDS, key=lambda p: -len(p[0])))
)
_SEP_MAP = dict(_SEP_WORDS)

_NO_SEP = re.compile(
    r"(?:不加|不要加|不加任何|无须加|不需要加)"
    r"(?:标点符号|标点|符号|分隔符|空格|空)"
    r"|直接连着写|连着写|紧挨着写|不隔开|连写"
)
_SYMS = {
    "、", "，", ",", ";", "；", "|", "/", "+", " ", "\n", "·", "→", "*", "＊",
    "－", "-", "：", ":", "／", "＋", "｜",
}

_SORT_ASC = re.compile(r"从\s*(?:小|低|前)\s*到|由\s*(?:小|低)\s*到|升序|从小到大|由小到大")
_SORT_DESC = re.compile(r"从\s*(?:大|高)\s*到|由\s*(?:大|高)\s*到|降序|从大到小|由大到小")
_SORT_WORD = re.compile(r"按\s*([^\s，,。；;：:、“”]{1,10}?)\s*(?:从|由|升序|降序|排序|排)")
_KEEP_ORDER = re.compile(r"保持原顺序|按原顺序|原顺序|顺序不变|保持顺序")
_FLIP = re.compile(r"倒过来|反过来|倒装|前后对调|互换位置|调换")
_FILTER = re.compile(r"挑出|挑出来|只挑|只保留|只把|筛选|只选|挑取|只留")
_NEG_CHARS = "别不无没勿非"


# ---------------------------------------------------------------- 基础工具

def _mask_quotes(text):
    """把中文引号内的内容替换成等长占位符，避免引号里的冒号干扰切分。"""
    out = list(text)
    for m in _QUOTED.finditer(text):
        for i in range(m.start() + 1, m.end() - 1):
            out[i] = "＿"
    return "".join(out)


def _data_cut(text, masked):
    """找到“指令：条目列表”的那一个冒号；从后往前找，取后面能切出至少两条的。"""
    cuts = [m.start() for m in _COLON.finditer(masked)]
    for pos in reversed(cuts):
        tail = text[pos + 1:]
        parts = [p.strip() for p in _LIST_SPLIT.split(tail) if p.strip()]
        if len(parts) >= 2 and len(tail) >= 3:
            return pos
    return None


def _to_num(value):
    if value is None:
        return None
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", str(value))
    return float(m.group(1)) if m else None


def _parse_item(raw):
    """条目拆成 (主名称, 括号内信息, 破折号后信息)。"""
    raw = raw.strip().strip(_TRIM)
    if not raw:
        return None
    paren = None
    body = raw
    m = _PAREN.search(raw)
    if m:
        paren = m.group(1).strip()
        body = (raw[:m.start()] + raw[m.end():]).strip()
    body = body.strip(_TRIM)
    if not body:
        return None
    tail = ""
    d = _DASH.search(body)
    if d:
        head = body[:d.start()].strip(_TRIM)
        tail = body[d.end():].strip(_TRIM)
        if head and tail:
            return head, paren, tail
    return body, paren, ""


def _template_words(template):
    words = []
    i = 0
    while i < len(template):
        for word in _PH:
            if template.startswith(word, i):
                words.append(word)
                i += len(word)
                break
        else:
            i += 1
    return words


_NUM_IN_TEXT = re.compile(r"-?\d+(?:\.\d+)?")


def _numeric(value):
    if not value:
        return None
    m = _NUM_IN_TEXT.search(str(value))
    return float(m.group(0)) if m else None


def _slots(item):
    head, paren, tail = item
    return {"head": head, "tail": tail, "paren": paren}


def _pick(word, slots, queue):
    """给占位词挑槽位：数字类占位优先取数值槽，否则按模板宽度取下一个未用槽。"""
    if any(w in word for w in NUM_WORDS):
        for name in list(queue):
            if _numeric(slots.get(name)):
                queue.remove(name)
                return name
    return queue.pop(0) if queue else None


def _render(template, item, flip):
    slots = _slots(item)
    order = ["tail", "head", "paren"] if flip else ["head", "tail", "paren"]
    queue = [name for name in order if slots.get(name)]
    out = []
    i = 0
    used = 0
    while i < len(template):
        for word in _PH:
            if template.startswith(word, i):
                name = _pick(word, slots, queue)
                piece = slots.get(name) if name else None
                if not piece:
                    return None
                out.append(piece)
                used += 1
                i += len(word)
                break
        else:
            out.append(template[i])
            i += 1
    if used < 2 or queue:
        return None
    return "".join(out)


def _sort_value(word, item):
    slots = _slots(item)
    if any(w in word for w in NUM_WORDS):
        for name in ("head", "paren", "tail"):
            num = _numeric(slots.get(name))
            if num is not None:
                return num
        return None
    return slots.get("head") or slots.get("tail")


def _find_sep(directive):
    """指令里最早出现的、未被否定的分隔符要求；返回 None 表示没要求。"""
    best_pos = None
    best_sym = None
    for m in _SEP_RE.finditer(directive):
        before = directive[max(0, m.start() - 3):m.start()]
        if any(ch in before for ch in _NEG_CHARS):
            continue
        if best_pos is None or m.start() < best_pos:
            best_pos, best_sym = m.start(), _SEP_MAP[m.group(0)]
    for m in _NO_SEP.finditer(directive):
        if best_pos is None or m.start() < best_pos:
            best_pos, best_sym = m.start(), ""
    for m in _QUOTED.finditer(directive):
        sym = m.group(1).strip()
        if sym in _SYMS and (best_pos is None or m.start() < best_pos):
            best_pos, best_sym = m.start(), sym
    return best_sym


def _marker(directive):
    if not _FILTER.search(directive):
        return None
    for m in _QUOTED.finditer(directive):
        text = m.group(1).strip().strip(_TRIM).strip("（）()[]【】《》〈〉「」")
        if text and len(text) <= 6 and text not in _SYMS and not _template_words(text):
            return text
    return None


# ---------------------------------------------------------------- 主入口

def answer(history, memory):
    if not isinstance(history, (list, tuple)) or len(history) != 1:
        return None
    text = history[0]
    if not isinstance(text, str) or len(text) < 8:
        return None
    if _DEDUPE.search(text):
        return None
    masked = _mask_quotes(text)
    cut = _data_cut(text, masked)
    if cut is None:
        return None
    directive = text[:cut]
    data = text[cut + 1:]

    items = [_parse_item(part) for part in _LIST_SPLIT.split(data)]
    items = [it for it in items if it and it[0]]
    if len(items) < 2:
        return None

    # 模板：引号里含两个以上字段槽位的说法，取最后一个（“倒过来写成「X」”取后一个）
    templates = [m.group(1).strip() for m in _QUOTED.finditer(directive)]
    templates = [t for t in templates if len(_template_words(t)) >= 2 and len(t) >= 3]
    template = templates[-1] if templates else None

    asc = bool(_SORT_ASC.search(directive))
    desc = bool(_SORT_DESC.search(directive))
    if _KEEP_ORDER.search(directive) and not (asc or desc):
        asc = desc = False
    marker = _marker(directive)

    if not (template or asc or desc or marker):
        return None

    if marker:
        kept = []
        for item in items:
            head, paren, tail = item
            if (paren and marker in paren) or marker in head or (tail and marker in tail):
                kept.append((head, None if paren and marker in paren else paren, tail))
        items = kept
        if not items:
            return None

    sep = _find_sep(directive)
    if template is None and sep is None:
        return None

    words = _template_words(template) if template else []
    sort_word = None
    if asc or desc:
        m = _SORT_WORD.search(directive)
        if m:
            candidate = m.group(1).strip(_TRIM)
            for word in _PH:
                if word in candidate:
                    sort_word = word
                    break
        if sort_word is None:
            for word in words:
                if any(w in word for w in NUM_WORDS):
                    sort_word = word
                    break
        if sort_word is None:
            sort_word = None

        def _key(pair):
            value = _sort_value(sort_word, pair)
            if isinstance(value, float):
                return (0, value, str(pair[0]))
            return (1, 0.0, str(value or pair[0]))

        items = sorted(items, key=_key, reverse=desc)

    if template:
        flip = bool(_FLIP.search(directive))
        rendered = [_render(template, item, flip) for item in items]
        if any(piece is None for piece in rendered):
            return None
        pieces = rendered
    else:
        pieces = [item[0] for item in items]
    pieces = [p for p in pieces if p]
    if not pieces:
        return None
    return 1.0, (sep or "").join(pieces)
