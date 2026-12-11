"""格式化席：对名单保序去重，并按指令要求的分隔符连接输出。"""

import re

# 分隔符关键词表：长词在前，保证"英文逗号"优先于"逗号"命中。
_SEP_TABLE = (
    ("英文逗号", ","),
    ("半角逗号", ","),
    ("英文的逗号", ","),
    ("中文逗号", "，"),
    ("全角逗号", "，"),
    ("英文分号", ";"),
    ("半角分号", ";"),
    ("中文分号", "；"),
    ("全角分号", "；"),
    ("顿号", "、"),
    ("竖线", "|"),
    ("竖杠", "|"),
    ("管道符", "|"),
    ("回车", "\n"),
    ("换行", "\n"),
    ("另起一行", "\n"),
    ("制表符", "\t"),
    ("斜杠", "/"),
    ("斜线", "/"),
    ("连字符", "-"),
    ("短横线", "-"),
    ("加号", "+"),
    ("空格", " "),
    ("逗号", ","),
    ("分号", ";"),
    ("冒号", "："),
)

_SEP_MAP = dict(_SEP_TABLE)
_SEP_RE = re.compile(
    "|".join(re.escape(k) for k in sorted(_SEP_MAP, key=len, reverse=True))
)

# 去重意图
_DEDUPE_RE = re.compile(
    r"去重|去重复|排重|去冗余|唯一化"
    r"|只保留(?:第一个|首个|一次|一个)"
    r"|(?:去掉|删除|删掉|清除|去除|剔除|拿掉)\S{0,6}重复"
    r"|重复\S{0,4}(?:去掉|删除|删掉|清除|去除|剔除|只留|留一次)"
    r"|不(?:要|含|留)重复"
)

# 名单片段：由列表分隔符串起来的短词
_ITEM = r"[^\s、，,;；|：:。！？!?\n]{1,16}"
_SPAN_RE = re.compile(rf"{_ITEM}(?:[、，,;；|\n]{_ITEM})+")
_STRONG_SPLIT = re.compile(r"[、，,;；|\n\r]+")
_WEAK_SPLIT = re.compile(r"\s+")
# 片段里混入指令词说明抓错了范围
_DIRECTIVE_STOP = re.compile(r"连接|输出|使用|采用|用|请|把|将|的|和|并|分隔|空格|取消|改成")
_LIST_SEP_CHARS = "、，,;；|"

_NUMBERING = re.compile(r"^[\s]*(?:\d{1,2}[.．、)）]|[①-⑳]|[（(]\d{1,2}[)）])[\s]*")
_WRAPS = "\"'“”‘’《》〈〉【】[]()（）「」"
_REVERSE_RE = re.compile(r"倒序|逆序|从后往前|反过来|反序")
_SORT_RE = re.compile(r"按字母序|字母顺序|按拼音|拼音序|按字典序|字典序")
_NEG_CHARS = "别不无没勿非"


def _find_sep(text):
    """取指令中最早出现的、未被否定的分隔符要求。"""
    for m in _SEP_RE.finditer(text):
        before = text[max(0, m.start() - 4):m.start()]
        if any(ch in before for ch in _NEG_CHARS):
            continue
        return _SEP_MAP[m.group(0)]
    return None


def _clean(item):
    item = item.strip().strip("\u3000")
    item = _NUMBERING.sub("", item)
    item = item.strip().strip(_WRAPS).strip()
    return item


def _dedupe(items):
    seen = set()
    out = []
    for item in items:
        if not item or item in seen:
            continue
        seen.add(item)
        out.append(item)
    return out


def _items_from(text):
    """从一段文本里抽出名单项；抽不到两段以上返回空列表。"""
    if not text:
        return []
    seg = text
    cut = max(seg.rfind("："), seg.rfind(":"))
    tail = seg[cut + 1:] if 0 <= cut < len(seg) - 1 else ""
    if tail and _SPAN_RE.search(tail):
        seg = tail
    else:
        spans = [s for s in _SPAN_RE.findall(seg) if not _DIRECTIVE_STOP.search(s)]
        if not spans:
            return []
        seg = max(spans, key=lambda s: sum(s.count(ch) for ch in _LIST_SEP_CHARS))
    raw = _STRONG_SPLIT.split(seg)
    if len(raw) <= 1:
        raw = _WEAK_SPLIT.split(seg)
    items = _dedupe([_clean(part) for part in raw])
    if len(items) < 2:
        return []
    return items


def answer(history, memory):
    if not history:
        return None
    texts = [turn for turn in history if isinstance(turn, str)]
    if not texts:
        return None
    # 单轮直接读整句；多轮时用户发言轮优先，其他轮补充分隔符与数据来源，
    # 靠后的说法覆盖靠前的说法。
    if len(history) == 1:
        directive_texts = texts
    else:
        directive_texts = [turn for turn in history[0::2] if isinstance(turn, str)]
        if not directive_texts:
            directive_texts = texts
        else:
            directive_texts = directive_texts + [t for t in texts if t not in directive_texts]
    if not any(_DEDUPE_RE.search(text) for text in directive_texts):
        return None
    sep = None
    for text in directive_texts:
        found = _find_sep(text)
        if found is not None:
            sep = found
    if sep is None:
        return None
    items = []
    for text in reversed(directive_texts):
        items = _items_from(text)
        if items:
            break
    if not items:
        return None
    scope = "".join(directive_texts)
    if _REVERSE_RE.search(scope):
        items = list(reversed(items))
    elif _SORT_RE.search(scope):
        items = sorted(items)
    return sep.join(items)
