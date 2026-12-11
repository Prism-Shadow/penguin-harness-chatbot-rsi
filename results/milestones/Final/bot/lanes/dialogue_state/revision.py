"""多轮改口撤回：追踪同一事项的初选/备选，按后轮撤回或改选给出最终值。

只读用户轮（history[0::2]）：
  * 事项 = 带时间值或房号/地点值的分句，标签取去掉数值后的残余文本；
  * 同一句里「备选/或者」分句记为前一个事项的备选值；
  * 初始轮之后的用户轮（含末轮问句的非疑问前半句）里，撤回语义词回到初选，
    改选语义词带上值则切到该值（含直接改到备选）；
  * 末轮必须是明确提问句，按问句与事项标签的共有词锁定被问事项，锁不定返回 None。
"""
from __future__ import annotations

import re

_Q_RE = re.compile(r"[?？]|哪个|哪一|哪间|哪家|哪里|哪儿|几点|几号|多少|什么|怎么|是否|还是|写哪|填哪")
_PRONOUN_Q = re.compile(r"它|这个|那个|这些|该|其")

_REVERT_RE = re.compile(
    r"撤回|作废|撤销|收回|取消刚才|取消那句|不算数|回到上一个|回到原来|回到最初|"
    r"按上一个|按原来|维持原来|维持原样|还是按原来|还是按之前|不改了|别改|不用改|放弃改|算了"
)
_SWITCH_RE = re.compile(
    r"改到|改去|改成|改为|改选|换到|换成|换回|调到|调整到|就用|就按|按这个|明确改|"
    r"定在|定为|确定用|改用|转到|挪到"
)
_ALT_RE = re.compile(r"备选|备着|另一个|或者|或是|也可以|后一个|另一间|另一处")
_NEW_RE = re.compile(r"另外|还有|同时|以及|再有|其次|除此之外")

_PLACE_RE = re.compile(
    r"\d{2,4}\s*(?:号)?\s*(?:录播间|教研室|实验室|会议室|办公室|活动室|工作室|演播室|"
    r"教室|机房|琴房|房间|室|厅|馆|楼)"
)
_TIME_RE = re.compile(
    r"(?:上午|下午|中午|晚上|早上|傍晚|凌晨|夜里|夜间)?\s*\d{1,2}\s*(?:点|时)(?:半|\d{1,2}\s*分)?"
)
_NUM_RE = re.compile(r"\d+")

_KW_STOP = {
    "今天", "明天", "后天", "昨天", "上午", "下午", "晚上", "中午", "早上", "刚才", "现在",
    "最终", "最后", "之前", "以后", "已经", "然后", "送到", "时间", "确认", "安排",
}
_STRIP_RE = re.compile(r"[\d\s，。；、！？：:,.!?;：\"'（）()《》【】…—-]")


def _user_turns(turns):
    return [str(t) for t in tuple(turns or ())[0::2]]


def _values(text):
    found = []
    for match in _PLACE_RE.finditer(text):
        num = _NUM_RE.search(match.group(0))
        if num:
            found.append({"kind": "place", "num": int(num.group()), "surface": match.group(0).strip()})
    for match in _TIME_RE.finditer(text):
        num = _NUM_RE.search(match.group(0))
        if num:
            found.append({"kind": "time", "num": int(num.group()), "surface": match.group(0).strip()})
    return found


def _pairs(text):
    clean = _STRIP_RE.sub("", text or "")
    return {clean[i:i + 2] for i in range(len(clean) - 1)}


def _overlap(left, right):
    return len(_pairs(left) & _pairs(right))


def _label(clause):
    text = _PLACE_RE.sub("", clause)
    text = _TIME_RE.sub("", text)
    text = _ALT_RE.sub("", text)
    return text.strip(" 　的")


def _known(topics, value):
    for topic in topics:
        for key in ("primary", "alternate"):
            item = topic[key]
            if item and item["kind"] == value["kind"] and item["num"] == value["num"]:
                return True
    return False


def _topics(users):
    topics = []
    for index, turn in enumerate(users):
        for statement in re.split(r"[；;。！!\n]", turn):
            current = None
            for clause in re.split(r"[，,、]", statement):
                clause = clause.strip()
                if not clause:
                    continue
                values = _values(clause)
                if not values:
                    continue
                value = values[0]
                alt_mark = bool(_ALT_RE.search(clause))
                new_mark = bool(_NEW_RE.search(clause))
                if alt_mark and not new_mark and current is not None and value["kind"] == current["kind"]:
                    if current["alternate"] is None and not _known(topics, value):
                        current["alternate"] = value
                    continue
                if _known(topics, value):
                    current = None
                    continue
                topic = {"label": _label(clause), "kind": value["kind"],
                         "primary": value, "alternate": None, "turn": index}
                topics.append(topic)
                current = topic
    return topics


def _relevance(statement, topic):
    if _overlap(statement, topic["label"]) > 0:
        return True
    for value in _values(statement):
        for key in ("primary", "alternate"):
            item = topic[key]
            if item and item["kind"] == value["kind"] and item["num"] == value["num"]:
                return True
    return False


def _pick(statement, topic, current):
    """在同一事项的改选分句里定位目标值：已述值优先，其次「备选」指代，最后新值。"""
    known = [item for item in (topic["primary"], topic["alternate"]) if item]
    for value in _values(statement):
        if value["kind"] != topic["kind"]:
            continue
        if any(item["kind"] == value["kind"] and item["num"] == value["num"] for item in known):
            return value
    if _ALT_RE.search(statement) and topic["alternate"] is not None:
        return topic["alternate"]
    fresh = [v for v in _values(statement)
             if v["kind"] == topic["kind"]
             and not any(item["kind"] == v["kind"] and item["num"] == v["num"] for item in known)]
    if len(fresh) == 1:
        return fresh[0]
    return None


def _final(topic, users):
    current = topic["primary"]
    revised = False
    for index in range(topic["turn"] + 1, len(users)):
        turn = users[index]
        if index == len(users) - 1:
            turn = re.split(r"[?？]", turn)[0]
        for statement in re.split(r"[；;。！!\n]", turn):
            if not statement.strip() or not _relevance(statement, topic):
                continue
            if _REVERT_RE.search(statement):
                current = topic["primary"]
                revised = True
                continue
            if not _SWITCH_RE.search(statement):
                continue
            target = _pick(statement, topic, current)
            if target is None:
                continue
            if target["kind"] != current["kind"] or target["num"] != current["num"]:
                current = target
                revised = True
    return current, revised


def _keyword(question, label):
    left = _STRIP_RE.sub("", label or "")
    right = _STRIP_RE.sub("", question or "")
    best = ""
    for start in range(len(left)):
        for end in range(start + 2, len(left) + 1):
            piece = left[start:end]
            if len(piece) > len(best) and piece in right and piece not in _KW_STOP:
                best = piece
    return best


def answer(history, memory=None):
    if history is None or len(history) < 2:
        return None
    users = _user_turns(history)
    if len(users) < 2:
        return None
    last = users[-1]
    if not last or not _Q_RE.search(last):
        return None
    topics = _topics(users[:-1])
    if not topics:
        return None
    if _PRONOUN_Q.search(last) and len(topics) >= 2:
        return None
    scored = []
    for topic in topics:
        score = len((_pairs(topic["label"]) & _pairs(last)) - _KW_STOP)
        scored.append((score, topic))
    top = max(score for score, _ in scored)
    if top <= 0:
        return None
    winners = [topic for score, topic in scored if score == top]
    if len(winners) != 1:
        return None
    topic = winners[0]
    value, revised = _final(topic, users)
    if not revised:
        return None
    word = _keyword(last, topic["label"])
    surface = value["surface"]
    if word and word in surface:
        surface = surface.replace(word, "").strip() or value["surface"]
    if word:
        text = "按您最后确认的安排，%s定在%s。" % (word, surface)
    else:
        text = "按您最后确认的安排，定在%s。" % surface
    return 1.0, text


def analyze(turns):
    users = _user_turns(turns)
    return {
        "user_turn_count": len(users),
        "revision_cue": any(_REVERT_RE.search(turn) or _SWITCH_RE.search(turn) for turn in users),
    }
