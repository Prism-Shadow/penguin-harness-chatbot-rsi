"""格式席单轮子技能：把“指令：条目清单”整理成模板记录稿。

三个跨场景通用算子（都不认具体专名、商品名、房间号或数值）：
1. 模板重排（扁平记录）：指令给出含两个字段槽位的引号模板与排序方向，
   条目是“字段1 字段2”的粘连串、或用模板中间符号分隔的串；
2. 枚举序重排：指令用“按X1到Xn”排好，枚举值本身充当第一字段，
   条目是“枚举值+余下字段”的粘连串；
3. 按时段合并：条目形如“键+时段+名”，模板是“键(时段:名,时段:名)”，
   按键分组、组内按时段模板成稿，组间用指令给出的符号连接。

只处理单轮（len(history) == 1）委托：多轮改稿交本席其他子技能。
"""
from __future__ import annotations

import re

__all__ = ["answer"]

# ---------------------------------------------------------------- 词表与正则

_RUN = re.compile(r"[A-Za-z\u4e00-\u9fff]+")
_QUOTED = re.compile(r"[“「『]([^”」』]{1,60})[”」』]")
_SYM_ONLY = re.compile(r"^[^A-Za-z0-9\u4e00-\u9fff]{1,4}$")

_SEP_WORDS = (
    ("英文逗号", ","), ("半角逗号", ","), ("中文逗号", "，"), ("全角逗号", "，"),
    ("英文分号", ";"), ("半角分号", ";"), ("中文分号", "；"), ("全角分号", "；"),
    ("右箭头", "->"), ("箭头", "->"), ("斜杠", "/"), ("斜线", "/"),
    ("竖线", "|"), ("顿号", "、"), ("加号", "+"),
    ("逗号", ","), ("分号", ";"),
)
_SEP_RE = re.compile(
    "|".join(re.escape(w) for w, _ in sorted(_SEP_WORDS, key=lambda p: -len(p[0])))
)
_SEP_MAP = dict(_SEP_WORDS)
_NEG_CHARS = "别不无没勿非"

_ASC = re.compile(
    r"从小到大|由小到大|从早到晚|由早到晚|从少到多|由少到多|从低到高|由低到高"
    r"|从前往后|由前到后|升序|正序"
)
_DESC = re.compile(
    r"从大到小|由大到小|从晚到早|由晚到早|从多到少|由多到少|从高到低|由高到低"
    r"|从后往前|由后到前|降序|倒序|逆序"
)
_TASK = re.compile(r"排|输出|格式|写成|改成|整理|合并|套|重排")

_ENUM = re.compile(r"((?:周|星期)[一二三四五六日天])\s*到\s*((?:周|星期)[一二三四五六日天])")
_NUM_ORDER = "一二三四五六日"

_NUMPFX = re.compile(
    r"^\d{1,4}(?:\.\d+)?"
    r"(?:年|月|日|号|岁|级|届|期|班|周|天|人|元|块|斤|公斤|厘米|米|件|台|层|栋)"
)

_GROUP_CUE = re.compile(r"合并|归并|合到一起|汇总成|按天|按日")
_KEY = re.compile(
    r"^(?:\d{4}年\d{1,2}月\d{1,2}[日号]|\d{1,2}月\d{1,2}[日号]"
    r"|\d{1,2}[日号]|\d{4}年|周[一二三四五六日天]|星期[一二三四五六日天])"
)
_STRIP = re.compile(r"^(?:班|组|次|场|时段|场次|生|岗位)")


# ---------------------------------------------------------------- 基础工具

def _mask_quotes(text):
    out = list(text)
    for m in _QUOTED.finditer(text):
        for i in range(m.start() + 1, m.end() - 1):
            out[i] = "＿"
    return "".join(out)


def _split_items(text):
    return [p.strip() for p in re.split(r"[、，,;；|]", text) if p.strip()]


def _find_sep(directive):
    """最早出现的、未被否定的分隔符要求；引号里纯符号也算要求。"""
    best = None
    best_pos = None
    for m in _SEP_RE.finditer(directive):
        before = directive[max(0, m.start() - 3):m.start()]
        if any(ch in before for ch in _NEG_CHARS):
            continue
        if best_pos is None or m.start() < best_pos:
            best_pos, best = m.start(), _SEP_MAP[m.group(0)]
    for m in _QUOTED.finditer(directive):
        sym = m.group(1).strip()
        if _SYM_ONLY.match(sym) and (best_pos is None or m.start() < best_pos):
            best_pos, best = m.start(), sym
    return best


def _cut(text):
    """在引号外找到第一条切分冒号，要求其后能切成两条以上条目。"""
    masked = _mask_quotes(text)
    for m in re.finditer(r"[：:]", masked):
        tail = text[m.end():]
        if len(_split_items(tail)) >= 2:
            return text[:m.start()], tail
    return None, None


def _templates(directive):
    out = []
    for m in _QUOTED.finditer(directive):
        body = m.group(1).strip()
        if _SYM_ONLY.match(body):
            continue
        if len(_RUN.findall(body)) >= 2:
            out.append(body)
    return out


def _enum_values(directive):
    m = _ENUM.search(directive)
    if not m:
        return None
    head, tail = m.group(1), m.group(2)
    prefix = "星期" if head.startswith("星期") else "周"
    a = _NUM_ORDER.find(head[-1])
    b = _NUM_ORDER.find(tail[-1])
    if a < 0 or b < 0:
        return None
    if b < a:
        a, b = b, a
    return [prefix + _NUM_ORDER[i] for i in range(a, b + 1)]


def _render(template, spans, first, second, blank=False):
    return (
        template[: spans[0][0]]
        + first
        + (template[spans[0][1]: spans[1][0]] or (" " if blank else ""))
        + second
        + template[spans[1][1]:]
    )


def _numeric(value):
    m = re.search(r"-?\d+(?:\.\d+)?", value)
    return float(m.group(0)) if m else None


# ---------------------------------------------------------------- 算子一/二：扁平记录

def _flat(template, directive, items, sep):
    spans = [m.span() for m in _RUN.finditer(template)]
    if len(spans) != 2:
        return None
    mid = template[spans[0][1]: spans[1][0]]

    fields = None
    order = None

    for cand in ("：", ":", "=", "＝"):
        if cand in mid and all(cand in it for it in items):
            fields = []
            for it in items:
                i = it.index(cand)
                head, tail = it[:i].strip(), it[i + len(cand):].strip()
                if not head or not tail:
                    return None
                fields.append((head, tail))
            break

    blank = False
    if fields is None:
        pairs = []
        for it in items:
            piece = re.split(r"\s+", it.strip())
            if len(piece) != 2 or not piece[0] or not piece[1]:
                pairs = []
                break
            pairs.append((piece[0], piece[1]))
        if pairs:
            fields, blank = pairs, True

    if fields is None:
        values = _enum_values(directive)
        if values:
            fields = []
            for it in items:
                hit = next((v for v in values if it.startswith(v)), None)
                if hit is None:
                    return None
                tail = it[len(hit):].strip()
                if not tail:
                    return None
                fields.append((hit, tail))
            order = values
        else:
            fields = []
            for it in items:
                m = _NUMPFX.match(it)
                if not m:
                    return None
                head, tail = m.group(0), it[m.end():].strip()
                if not head or not tail:
                    return None
                fields.append((head, tail))

    if order is not None:
        fields.sort(key=lambda p: order.index(p[0]))
    else:
        asc = bool(_ASC.search(directive))
        desc = bool(_DESC.search(directive))
        if not (asc or desc):
            return None
        # 排序键取指令点名的那个槽位（“按数量…”对应模板里的哪个字段），否则默认首字段
        index = 0
        m = re.search(r"按(.{1,10}?)(?:从|由|升序|降序|排列|排好|排)", directive)
        if m:
            cand = m.group(1)
            for idx, (a, b) in enumerate(spans):
                run = template[a:b]
                if run and (run in cand or cand in run):
                    index = idx
                    break
        keyed = []
        for head, tail in fields:
            value = head if index == 0 else tail
            num = _numeric(value)
            if num is None:
                return None
            keyed.append((num, head, tail))
        keyed.sort(key=lambda t: t[0], reverse=desc)
        fields = [(h, t) for _, h, t in keyed]

    if sep is None:
        return None
    return sep.join(
        _render(template, spans, head, tail, blank) for head, tail in fields
    )


# ---------------------------------------------------------------- 算子三：按时段合并

def _merge(template, directive, items, sep):
    if not _GROUP_CUE.search(directive):
        return None
    m = re.search(r"[（(]([^（）()]+)[）)]", template)
    if not m:
        return None
    inner = m.group(1)
    prefix = template[: m.start()]
    if not _RUN.search(prefix):
        return None
    if "," in inner:
        inner_sep = ","
    elif "，" in inner:
        inner_sep = "，"
    else:
        return None

    pairs = []
    for part in re.split(r"[,，、]", inner):
        pm = re.match(r"^\s*(.{1,4}?)\s*([:：])\s*(.+?)\s*$", part)
        if not pm:
            return None
        label, colon = pm.group(1), pm.group(2)
        if not _RUN.fullmatch(label):
            return None
        pairs.append((label, colon))
    if len(pairs) < 2:
        return None

    labels = [label for label, _ in pairs]
    order = []
    data = {}
    for it in items:
        km = _KEY.match(it)
        if not km:
            return None
        key = km.group(0)
        rest = it[len(key):].lstrip()
        hit = next((label for label in labels if rest.startswith(label)), None)
        if hit is None:
            return None
        value = _STRIP.sub("", rest[len(hit):]).strip()
        if not value:
            return None
        if key not in data:
            data[key] = {}
            order.append(key)
        data[key][hit] = value

    if sep is None:
        return None
    out = []
    for key in order:
        cells = []
        for label, colon in pairs:
            value = data[key].get(label)
            if not value:
                return None
            cells.append(label + colon + value)
        head = _RUN.sub(lambda _m: key, prefix, count=1) if prefix else key
        out.append(head + "(" + inner_sep.join(cells) + ")")
    return sep.join(out)


# ---------------------------------------------------------------- 主入口

def answer(history, memory):
    if not isinstance(history, (list, tuple)) or len(history) != 1:
        return None
    text = history[0]
    if not isinstance(text, str) or len(text) < 10:
        return None

    directive, data = _cut(text)
    if directive is None or not _TASK.search(directive):
        return None
    items = _split_items(data)
    if len(items) < 2:
        return None
    templates = _templates(directive)
    if not templates:
        return None
    sep = _find_sep(directive)

    for template in reversed(templates):
        body = template
        if _GROUP_CUE.search(directive) and re.search(r"[（(][^（）()]+[）)]", body):
            out = _merge(body, directive, items, sep)
        else:
            out = _flat(body, directive, items, sep)
        if out:
            return 1.0, out
    return None
