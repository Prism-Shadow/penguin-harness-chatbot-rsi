"""格式席单轮子技能：把“指令：材料”整理成指定形态。

覆盖四类通用算子（都不依赖具体专名/数值）：
1. 起终点简写：材料是“从X开往Y”的若干条，按“起点~终点”模板合并，条间用指定符号；
2. 英文词提取：材料里夹杂拉丁字母词，按出现顺序抽取（可要求全小写），用指定符号连接；
3. 词缀裁剪：每个条目去掉开头/末尾的指定字词，再用指定符号连接；
4. 字段模板套写：条目形如“名称(附属信息)”，按“字段:字段”模板挑选槽位，可先按某字段排序。

只处理单轮（len(history) == 1）且末段带明确“指令 + 材料”结构的委托；
去重类委托归 bot/formatting.py，本模块直接放弃。
"""
from __future__ import annotations

import re

__all__ = ["answer"]

# ---------------------------------------------------------------- 基础词表

_SYMS = {
    "~", "～", "|", "｜", "-", "－", "—", "、", "，", ",", ";", "；", "/", "／",
    "＋", "+", "·", "→", " ", "\n", "：", ":", "＊", "*",
}

_SEP_WORDS = (
    ("英文逗号", ","), ("半角逗号", ","), ("英文的逗号", ","),
    ("中文逗号", "，"), ("全角逗号", "，"),
    ("英文分号", ";"), ("半角分号", ";"),
    ("中文分号", "；"), ("全角分号", "；"),
    ("顿号", "、"), ("竖线", "|"), ("竖杠", "|"), ("管道符", "|"),
    ("波浪号", "~"), ("浪纹号", "~"), ("短横线", "-"), ("连字符", "-"),
    ("斜杠", "/"), ("斜线", "/"), ("加号", "+"), ("省略号", "……"),
    ("制表符", "\t"), ("换行", "\n"), ("回车", "\n"), ("另起一行", "\n"),
    ("空格", " "), ("逗号", "，"), ("分号", "；"),
)
_SEP_MAP = dict(_SEP_WORDS)
_SEP_RE = re.compile(
    "|".join(re.escape(w) for w, _ in sorted(_SEP_WORDS, key=lambda p: -len(p[0])))
)
_QUOTED = re.compile(r"[“「『\"]([^”」』\"]{1,60})[”」』\"]")
_NEG_CHARS = "别不无没勿非"
_JOINISH = re.compile(r"隔开|连接|分隔|分开|拼成|串成|连起来|连成")
_TEMPLATE_COLON = re.compile(r"[：:]")
_DEDUPE = re.compile(r"去重|去重复|排重|去冗余|唯一化")

_ITEM_SPLIT = re.compile(r"[、，,;；|\n]+")


# ---------------------------------------------------------------- 通用工具

def _mask(text):
    """引号内内容换成等长占位符，避免模板里的符号干扰材料切分。"""
    out = list(text)
    for m in _QUOTED.finditer(text):
        for i in range(m.start() + 1, m.end() - 1):
            out[i] = "＿"
    return "".join(out)


def _data_cut(text, masked):
    """取“指令：材料”的分界冒号（最后出现的、后面还有足够材料的那个）。"""
    for m in reversed(list(re.finditer(r"[：:]", masked))):
        tail = text[m.start() + 1:]
        if len(tail.strip()) >= 4:
            return m.start()
    return None


def _find_sep(directive, masked):
    """找指令要求的连接符号：优先“用…隔开/连接”这种贴近连接动词的说法。"""
    cands = []
    for m in _SEP_RE.finditer(masked):
        before = directive[max(0, m.start() - 3):m.start()]
        if any(ch in before for ch in _NEG_CHARS):
            continue
        cands.append((m.start(), _SEP_MAP[m.group(0)]))
    for m in _QUOTED.finditer(directive):
        content = m.group(1).strip()
        if content in _SYMS and not _TEMPLATE_COLON.search(content):
            cands.append((m.start(), content))
    if not cands:
        return None

    def _rank(pair):
        pos, _ = pair
        follow = directive[pos:pos + 18]
        return (0 if _JOINISH.search(follow) else 1, pos)

    cands.sort(key=_rank)
    return cands[0][1]


def _templates(directive):
    """引号里的模板片段（含字段占位或起终点占位的那种）。"""
    return [m.group(1).strip() for m in _QUOTED.finditer(directive)]


def _entries(data):
    """材料切成条目：优先顿号/逗号/竖线，切不开再按空白。"""
    body = data.strip().strip("。！？!?")
    parts = [p.strip() for p in _ITEM_SPLIT.split(body) if p.strip()]
    if len(parts) < 2:
        parts = [p.strip() for p in re.split(r"[\s\u3000]+", body) if p.strip()]
    return parts


def _short_sort(directive):
    """返回 (是否排序, 是否降序)。"""
    asked = bool(re.search(
        r"排序|排列|升序|降序|倒序|字母序|字典序|从[A-Za-z]到[A-Za-z]", directive))
    if not asked:
        return False, False
    desc = bool(re.search(r"从\s*[Zz]\s*到\s*[Aa]|降序|倒序|从大到小|由大到小|从后往前", directive))
    return True, desc


# ---------------------------------------------------------------- 算子一：起终点简写

_ROUTE_SLOT = re.compile(r"起点|终点|始发|出发|到达|目的|去向|首站|末站|起讫|上车站|下车站")
_PAIR = re.compile(
    r"从([^\s，,；;、。]{1,12}?)(?:开往|发往|驶往|驶向|去往|开去|到|至)"
    r"([^\s，,；;、。]{1,12})"
)


def _route(directive, data, sep):
    pairs = _PAIR.findall(data)
    if len(pairs) < 1:
        return None
    inner = None
    for content in _templates(directive):
        for i, ch in enumerate(content):
            if ch in _SYMS and ch not in " ：:":
                if _ROUTE_SLOT.search(content[:i]) and _ROUTE_SLOT.search(content[i + 1:]):
                    inner = ch
                    break
        if inner:
            break
    if inner is None:
        return None
    if len(pairs) > 1 and sep is None:
        return None
    return (sep or "").join(inner.join(pair) for pair in pairs)


# ---------------------------------------------------------------- 算子二：英文词提取

_EXTRACT = re.compile(r"提取|挑出|抽出|列出|摘出|找出|筛出")
_LATIN_HINT = re.compile(r"英文|英语|字母|拉丁|术语|缩写")
_LOWER = re.compile(r"小写")


def _latin(directive, data, sep):
    if not _EXTRACT.search(directive) or not _LATIN_HINT.search(directive):
        return None
    words = re.findall(r"[A-Za-z]{2,}", data)
    if len(words) < 2 or sep is None:
        return None
    if _LOWER.search(directive):
        words = [w.lower() for w in words]
    return sep.join(words)


# ---------------------------------------------------------------- 算子三：词缀裁剪

_TRIM_MARK = re.compile(r"末尾|结尾|最后|尾部|后面")
_HEAD_MARK = re.compile(r"开头|前面|首个|首字")
_REMOVE = re.compile(r"去掉|删掉|删除|去除|剔除|抹掉|省掉|裁掉|削掉")


def _affix(directive, data, sep):
    if not _REMOVE.search(directive):
        return None
    tail = bool(_TRIM_MARK.search(directive))
    head = bool(_HEAD_MARK.search(directive))
    if not (tail or head):
        return None
    word = None
    for content in _templates(directive):
        text = content.strip()
        if text and len(text) <= 4 and text not in _SYMS:
            word = text
            break
    if word is None:
        m = re.search(r"的\s*([\u4e00-\u9fffA-Za-z]{1,4})\s*字", directive)
        if m:
            word = m.group(1)
    if not word or sep is None:
        return None
    parts = _entries(data)
    if len(parts) < 2:
        return None
    out = []
    for part in parts:
        before = part
        if head and part.startswith(word):
            part = part[len(word):].strip()
        elif tail and part.endswith(word):
            part = part[: -len(word)].strip()
        if part == before and len(parts) < 3:
            # 条目都不带该字词时说明抓错了裁剪字，放弃而不是硬切
            return None
        if not part:
            return None
        out.append(part)
    if len(out) < 2:
        return None
    return sep.join(out)


# ---------------------------------------------------------------- 算子四：字段模板套写

_CODE_SLOT = re.compile(r"代码|编号|号码|序号|代号|缩写|字母|拼音|英文|型号|尾号")
_NAME_SLOT = re.compile(r"名|标题|姓|城市|单位|物品|项目|内容|菜|店|站|人")
_PAREN = re.compile(r"[（(]([^（）()]{1,20})[）)]")
_TEMPLATE_SPLIT = re.compile(r"[：:／/·]")
_TRIM_CHARS = " \u3000\"'“”‘’《》〈〉【】[]「」『』"


def _slot_kind(part):
    if _CODE_SLOT.search(part):
        return "code"
    if _NAME_SLOT.search(part):
        return "name"
    return None


def _code_template(directive):
    """引号内形如“代码:站名”的字段模板，返回 [(字段类型, 字面量), ...]。"""
    for content in _templates(directive):
        if not _TEMPLATE_SPLIT.search(content):
            continue
        pieces = re.split(r"([：:／/·])", content)
        kinds = []
        ok = True
        for piece in pieces:
            if piece in ("：", ":", "／", "/", "·"):
                kinds.append(("lit", piece))
                continue
            kind = _slot_kind(piece)
            if kind is None:
                ok = False
                break
            kinds.append((kind, piece))
        if not ok or len(kinds) != 3:
            continue
        slots = {k for k, _ in kinds if k != "lit"}
        if slots == {"code", "name"}:
            return kinds
    return None


def _field_entries(data):
    out = []
    for part in _entries(data):
        part = part.strip().strip(_TRIM_CHARS)
        m = _PAREN.search(part)
        if m:
            code = m.group(1).strip(_TRIM_CHARS)
            name = (part[:m.start()] + part[m.end():]).strip(_TRIM_CHARS)
        else:
            code, name = "", part
        if not name:
            return None
        out.append({"code": code, "name": name})
    return out


def _fields(directive, data, sep):
    kind_list = _code_template(directive)
    if kind_list is None:
        return None
    entries = _field_entries(data)
    if not entries or len(entries) < 2:
        return None
    if any(not e.get("code") for e in entries):
        return None
    asked, desc = _short_sort(directive)
    if asked:
        m = re.search(r"按\s*([^\s，,。；;：:、]{1,10}?)\s*(?:字母|从|由|排序|升序|降序|排)", directive)
        key = "code"
        if m and _slot_kind(m.group(1)) == "name":
            key = "name"
        entries.sort(key=lambda e: (e[key].upper(), e["name"]), reverse=desc)
    if sep is None:
        return None
    rendered = []
    for entry in entries:
        rendered.append("".join(
            piece if kind == "lit" else entry[kind] for kind, piece in kind_list))
    return sep.join(rendered)


# ---------------------------------------------------------------- 主入口

def answer(history, memory):
    if not isinstance(history, (list, tuple)) or len(history) != 1:
        return None
    text = history[0]
    if not isinstance(text, str) or len(text) < 8:
        return None
    if _DEDUPE.search(text):
        return None
    masked = _mask(text)
    cut = _data_cut(text, masked)
    if cut is None:
        return None
    directive = text[:cut]
    data = text[cut + 1:]
    if not data.strip():
        return None
    sep = _find_sep(directive, masked)
    for operator in (_route, _latin, _affix, _fields):
        out = operator(directive, data, sep)
        if out:
            return 1.0, out
    return None
