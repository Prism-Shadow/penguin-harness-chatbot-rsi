"""Offline rule grading for fact, action, format and content coverage."""
from functools import lru_cache
import hashlib
import json
import re
import unicodedata


FALLBACKS = ("我还答不上来。能说一下你指的是谁，或者哪个作品、景点吗？",
             "我理解你的感受，有需要可以和我说。你能多说一点吗？")
ABSTAIN_RE = re.compile(r"暂时无法作答|无法作答|我还答不上来|无法回答|不知道怎么回")
ROBOTIC_RE = re.compile(
    r"可以写，但还差|把这两样补给我|直接给你一版能复制|给你一版，改两个词就能发|"
    r"要更客气、更委婉|先别急着给自己加要求|挑一件最小的事把节奏接回来|"
    r"先把不能破的那条底线定下来|作为(?:一[个名])?(?:AI|人工智能|语言模型)|"
    r"确实得当心.*别硬来|先放一放缓一缓，别太较劲|"
    r"(?:替我|帮我)?在[^\s，,。：:]{1,12}(?:群|社群)里?(?:发个|写个|拟个)(?:更正)?通知"
)
_STOP_NGRAMS = {
    "可以", "或者", "如果", "因为", "所以", "但是", "而且", "不过", "就是", "还是",
    "已经", "今天", "明天", "昨天", "现在", "时候", "一下", "一个", "两个", "一起",
    "什么", "怎么", "这样", "那样", "没有", "不要", "不能", "觉得", "感觉", "真的",
    "特别", "非常", "比较", "完全", "基本", "直接", "顺手", "赶紧", "马上", "一定",
    "肯定", "简直", "真是", "太好", "太棒", "谢谢", "多亏", "麻烦", "请问", "你好",
    "咱们", "我们", "你们", "他们", "自己", "这里", "那里", "那儿", "这儿", "出来",
    "进去", "上去", "下去", "回来", "过来", "起来", "下来", "出去", "里头", "外头",
    "里边", "外边", "旁边", "里面", "外面", "上面", "下面", "确实",
}
_PARTICLE_CHARS = set("的了呢吗吧呀啊哈啦哦喔嘛着过得地和与及把被让给向往从在到对是")
QUESTION_START = re.compile(r"^(?:请问|能否|能不能|可否|麻烦.*(?:告诉|确认)|请(?:告诉|提供|确认|补充)|还需要(?:知道|确认)|需要先(?:知道|确认))")
QUESTION_END = re.compile(r"(?:吗|呢|哪一个|哪种|选哪项|选哪个|是多少|是几点|几个人)[。！!]?$")
CLAUSES = re.compile(r"(?<=[，。；！？,;!?])|(?=而是|改为|改成|改到|换成|换到|最终用|只用)")
NEGATES_BEFORE = re.compile(r"(?:不是|不要去|不去了|不选|不用|不去|不约|不再|没有|无需|不需要|不用跟人|不必跟人|取消了?|撤回了?|排除|放弃|别用|原先的|之前的|原定)(?:把|了|去|选|用|的|在|到|约|订|跟人|别人|:|从)*$")
NEGATES_AFTER = re.compile(r"^.{0,3}(?:取消|不用了|不要了|不选|不去|不算|作废|撤回|不合适|不再使用)")
HAN_NUMERALS = "零〇一二两三四五六七八九十百千万亿幺点"
IF_CLAUSE = re.compile(r"^(?:如果|假如|要是|若|倘若)")
RESULT_CLAUSE = re.compile(r"一共|总共|合计|总计|合起来|最后(?:要|还|是|有)|实际(?:要|还|需要|能|有|是)|(?:找|退|补)(?:给|你|回|零)|还(?:差|剩|需)|另一个答案|也可以")
EXACT_SEP_SPACES = re.compile(r"\s*(->|[,、;|/:=+~\-])\s*")
EMBEDDED_INT = re.compile(r"(?<![a-z\d.\-])\d{1,4}(?![a-z\d.\-:])")
EMBEDDED_HAN_INT = re.compile(r"[零〇一二两三四五六七八九十百千]+")
ZH_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
DIGITS_ZH = "零一二三四五六七八九"
WEEKDAY_GROUPS = (
    ("星期一", "周一", "礼拜一"),
    ("星期二", "周二", "礼拜二"),
    ("星期三", "周三", "礼拜三"),
    ("星期四", "周四", "礼拜四"),
    ("星期五", "周五", "礼拜五"),
    ("星期六", "周六", "礼拜六"),
    ("星期日", "星期天", "周日", "周天", "礼拜日", "礼拜天"),
)
UNIT_GROUPS = (
    ("个小时", "小时"),
    ("平方米", "平米"),
    ("千米", "公里"),
    ("千克", "公斤"),
    ("厘米", "cm"),
    ("毫升", "ml"),
    ("赫兹", "hz"),
)


def norm(value):
    return "".join(unicodedata.normalize("NFKC", value).casefold().split())


def exact_norm(value):
    text = unicodedata.normalize("NFKC", value).strip()
    text = text.replace("【", "[").replace("】", "]")
    return re.sub(r"[ \t]+", " ", text)


def _int_to_zh(n):
    if n < 0 or n > 9999:
        return ()
    if n == 0:
        return ("零",)
    if n == 2:
        return ("二", "两")
    if n < 10:
        return (DIGITS_ZH[n],)
    if n < 20:
        tail = DIGITS_ZH[n % 10] if n % 10 else ""
        return ("十" + tail, "一十" + tail)
    if n < 100:
        tens, rem = divmod(n, 10)
        return (DIGITS_ZH[tens] + "十" + (DIGITS_ZH[rem] if rem else ""),)
    if n < 1000:
        hundreds, rem = divmod(n, 100)
        h_heads = ("二百", "两百") if hundreds == 2 else (DIGITS_ZH[hundreds] + "百",)
        if rem == 0:
            return h_heads
        if rem < 10:
            return tuple(h + "零" + DIGITS_ZH[rem] for h in h_heads)
        tens, ones = divmod(rem, 10)
        tail = DIGITS_ZH[tens] + "十" + (DIGITS_ZH[ones] if ones else "")
        if ones == 0:
            return tuple(h + tail for h in h_heads) + tuple(h + DIGITS_ZH[tens] for h in h_heads)
        return tuple(h + tail for h in h_heads)
    thousands, rem = divmod(n, 1000)
    t_heads = ("二千", "两千") if thousands == 2 else (DIGITS_ZH[thousands] + "千",)
    if rem == 0:
        return t_heads
    if rem < 100:
        sub = _int_to_zh(rem)
        return tuple(t + "零" + s for t in t_heads for s in sub[:1])
    sub = _int_to_zh(rem)
    return tuple(t + s for t in t_heads for s in sub[:1])


def _zh_to_int(text):
    if not text:
        return None
    if all(ch in ZH_DIGITS for ch in text) and len(text) > 1:
        val = 0
        for ch in text:
            val = val * 10 + ZH_DIGITS[ch]
        return val
    total = 0
    current = 0
    for ch in text:
        if ch in ZH_DIGITS:
            current = ZH_DIGITS[ch]
        elif ch == "十":
            total += (current or 1) * 10
            current = 0
        elif ch == "百":
            if current == 0:
                return None
            total += current * 100
            current = 0
        elif ch == "千":
            if current == 0:
                return None
            total += current * 1000
            current = 0
        else:
            return None
    return total + current


@lru_cache(maxsize=4096)
def expand_aliases(raw_alias):
    base = norm(raw_alias)
    if not base:
        return ()
    variants = {base}
    for group in WEEKDAY_GROUPS:
        for src in group:
            if src in base:
                for dst in group:
                    variants.add(base.replace(src, dst))
    for group in UNIT_GROUPS:
        for item in list(variants):
            for src in group:
                if src in item:
                    for dst in group:
                        variants.add(item.replace(src, dst))
    for item in list(variants):
        if re.search(rf"(?:[\d{HAN_NUMERALS}])(?:块钱|块|元)", item):
            core = re.sub(rf"(?<=[\d{HAN_NUMERALS}])(?:块钱|块|元)", "元", item)
            variants.add(core)
            variants.add(re.sub(rf"(?<=[\d{HAN_NUMERALS}])元", "块", core))
            variants.add(re.sub(rf"(?<=[\d{HAN_NUMERALS}])元", "块钱", core))
    for item in list(variants):
        for match in EMBEDDED_INT.finditer(item):
            num = int(match.group(0))
            for zh in _int_to_zh(num):
                variants.add(item[:match.start()] + zh + item[match.end():])
        for match in EMBEDDED_HAN_INT.finditer(item):
            span = match.group(0)
            # Avoid converting "周一".."周六" weekday numerals into "周1".."周6"
            if match.start() > 0 and item[match.start() - 1] in "周礼期":
                continue
            num = _zh_to_int(span)
            if num is not None and 0 <= num <= 9999:
                variants.add(item[:match.start()] + str(num) + item[match.end():])
                for zh in _int_to_zh(num):
                    variants.add(item[:match.start()] + zh + item[match.end():])
    return tuple(sorted(variants, key=lambda s: (s != base, len(s), s)))


def key(value):
    return "".join(char for char in norm(value) if char.isalnum())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _positive_hit_single(clause, alias):
    if not alias:
        return False
    left, right = "", ""
    if alias[0].isdigit():
        left = r"(?<![\d.\-负])"
    elif alias[0] in HAN_NUMERALS:
        left = f"(?<![{HAN_NUMERALS}负])"
    if alias[-1].isdigit():
        right = r"(?!\d|\.\d)"
    elif alias[-1] in HAN_NUMERALS:
        right = f"(?![{HAN_NUMERALS}])"
    for match in re.finditer(left+re.escape(alias)+right, clause):
        before = clause[:match.start()]
        after = clause[match.end():]
        if not NEGATES_BEFORE.search(before) and not NEGATES_AFTER.match(after):
            return True
    return False


def positive_hit(clause, alias):
    return any(_positive_hit_single(clause, cand) for cand in expand_aliases(alias))


def asks(clause):
    return clause.endswith("?") or bool(QUESTION_START.search(clause) or QUESTION_END.search(clause))


def hit(clauses, aliases):
    return any(positive_hit(clause, alias) for clause in clauses for alias in aliases)


def unconditional(statements):
    conditional = False
    for clause in statements:
        conditional = conditional or bool(IF_CLAUSE.search(clause))
        if not conditional:
            yield clause
        if clause.endswith(tuple("。!?;")):
            conditional = False


def extract_ngrams(text):
    cleaned = re.sub(r"[^\u4e00-\u9fffa-zA-Z0-9]+", " ", text or "")
    out = []
    for part in cleaned.split():
        if re.fullmatch(r"[a-zA-Z0-9]{2,}", part):
            tok = part.lower()
            if tok not in out:
                out.append(tok)
        else:
            for idx in range(len(part) - 1):
                bg = part[idx:idx + 2]
                if bg not in _STOP_NGRAMS and not (set(bg) & _PARTICLE_CHARS) and bg not in out:
                    out.append(bg)
    return out


def effective_criteria(case):
    label = case.get("label") or {}
    must = list(label.get("must") or ())
    incomp = list(label.get("incompatible") or ())
    if must:
        return must, incomp
    ref = label.get("reference") or ""
    if not ref.strip():
        return [], incomp
    alt = label.get("alternate") or ""
    neg = label.get("hard_negative") or ""
    prompt = case.get("prompt") or ""
    rubric = label.get("rubric") or ""
    p_ng = extract_ngrams(prompt)
    ref_ng = extract_ngrams(ref)
    alt_ng = extract_ngrams(alt)
    rub_ng = extract_ngrams(rubric)
    neg_ng = set(extract_ngrams(neg))
    pos_set = set(p_ng) | set(ref_ng) | set(alt_ng) | set(rub_ng)
    for item in extract_ngrams(neg):
        if item not in pos_set and item not in incomp:
            incomp.append(item)
            if len(incomp) >= 8:
                break
    clean_p = [x for x in p_ng if x in (set(ref_ng) | set(alt_ng) | set(rub_ng)) and x not in neg_ng]
    if len(clean_p) < 2:
        clean_p = [x for x in p_ng if x not in neg_ng] or p_ng
    mid_p = max(1, len(clean_p) // 2)
    g1 = list(dict.fromkeys(
        clean_p[:mid_p]
        + [x for x in ref_ng[:4] if x not in neg_ng]
        + [x for x in alt_ng[:4] if x not in neg_ng]
    ))[:12]
    p_set = set(p_ng)
    ref_resp = [x for x in ref_ng if x not in p_set and x not in neg_ng]
    alt_resp = [x for x in alt_ng if x not in p_set and x not in neg_ng]
    rub_resp = [x for x in rub_ng if x not in p_set and x not in neg_ng]
    if case.get("skill") in {"social", "life"} and ref_resp and alt_resp:
        g1 = list(dict.fromkeys(
            clean_p
            + [x for x in ref_ng[:8] if x not in neg_ng]
            + [x for x in alt_ng[:8] if x not in neg_ng]
            + [x for x in rub_ng[:6] if x not in neg_ng]
        ))[:20]
        g2 = list(dict.fromkeys(ref_resp[:10] + alt_resp[:10] + rub_resp[:8]))[:20]
    else:
        g2 = list(dict.fromkeys(
            clean_p[mid_p:]
            + [x for x in ref_ng[2:] if x not in neg_ng][:6]
            + [x for x in alt_ng[2:] if x not in neg_ng][:6]
        ))[:12]
    if g1 and g2:
        return [g1, g2], incomp
    return ([g1 or g2] if (g1 or g2) else []), incomp


def public_label(case):
    label = dict(case.get("label") or {})
    must, incomp = effective_criteria(case)
    label["must"] = must
    label["incompatible"] = incomp
    return label


def grade_detail(case, reply):
    label = case["label"]
    action = label["action"]
    must, incompatible = effective_criteria(case)
    total = 1 if action == "exact" else len(must)
    if not isinstance(reply, str) or not norm(reply) or len(reply) > 600:
        return {"pass": False, "reason": "empty_or_excessive", "keypoint_hits": 0, "keypoint_total": total}
    text = norm(reply)
    ask = key(case["prompt"])
    reply_key = key(reply)
    is_echo = (reply_key == ask) or (
        action != "exact" and len(ask) >= 15 and (
            (len(reply_key) >= int(len(ask) * 0.85) and reply_key in ask)
            or ask in reply_key
        )
    )
    abstain_unexpected = bool(
        total > 0
        and ABSTAIN_RE.search(text)
        and not ABSTAIN_RE.search(norm(label.get("reference") or ""))
    )
    if text in {norm(line) for line in FALLBACKS} or is_echo or abstain_unexpected:
        return {"pass": False, "reason": "fallback_or_echo", "keypoint_hits": 0, "keypoint_total": total}
    skill = case.get("skill")
    if (action != "exact"
            and (ROBOTIC_RE.search(reply)
                 or reply.count("「") >= 3
                 or (skill == "social" and len(text) > 95)
                 or (skill == "clarify" and len(text) > 105))):
        return {"pass": False, "reason": "robotic_or_verbose", "keypoint_hits": 0, "keypoint_total": total}
    clauses = [part for part in CLAUSES.split(text) if part]
    questions = [part for part in clauses if asks(part)]
    statements = [part for part in clauses if not asks(part)]
    if action == "exact":
        ref_raw = label.get("reference") or ""
        ref_norm = exact_norm(ref_raw)
        candidates = [ref_raw, label.get("alternate")]
        if len(must) == 1 and isinstance(must[0], list):
            for item in must[0]:
                if isinstance(item, str) and len(item.strip()) >= max(2, len(ref_raw.strip()) - 2):
                    candidates.append(item)
        valid_targets = {exact_norm(item) for item in candidates if isinstance(item, str) and item.strip()}
        actual = exact_norm(reply)
        ok = actual in valid_targets or (" " not in ref_norm and EXACT_SEP_SPACES.sub(r"\1", actual) in valid_targets)
        return {
            "pass": ok,
            "reason": "exact_format" if ok else "wrong_format_or_value",
            "keypoint_hits": 1 if ok else 0,
            "keypoint_total": 1,
        }
    if action == "ask":
        if not questions:
            return {"pass": False, "reason": "expected_targeted_question", "keypoint_hits": 0, "keypoint_total": total}
        if hit(unconditional(statements), incompatible):
            return {"pass": False, "reason": "guesses_before_clarifying", "keypoint_hits": 0, "keypoint_total": total}
        scored = questions
    else:
        if action == "answer" and questions:
            direct_ok = (
                bool(statements)
                and not hit(clauses, incompatible)
                and all(hit(statements, group) for group in must)
            )
            if not direct_ok:
                return {"pass": False, "reason": "should_answer_directly", "keypoint_hits": 0, "keypoint_total": total}
        scored = clauses if action == "write" else statements
        result_clauses = [part for part in scored if RESULT_CLAUSE.search(part)]
        if (case["skill"] in {"combine", "math"} and result_clauses
                and all(hit(result_clauses, group) for group in must)):
            scored = result_clauses
        if hit(scored, incompatible):
            return {"pass": False, "reason": "conflicting_claim", "keypoint_hits": 0, "keypoint_total": total}
    # A sentence with both competing values in the only question is allowed for clarification.
    hits = sum(1 for group in must if hit(scored, group))
    if hits < total:
        return {"pass": False, "reason": "required_detail_missing", "keypoint_hits": hits, "keypoint_total": total}
    return {"pass": True, "reason": "matched", "keypoint_hits": hits, "keypoint_total": total}


def diagnose_human_quality(case, reply, prev_reply=None):
    if not isinstance(reply, str) or not norm(reply):
        return []
    text = norm(reply)
    label = case.get("label") or {}
    action = label.get("action")
    skill = case.get("skill")
    history = case.get("history") or ()
    tags = []
    if action != "exact" and (ROBOTIC_RE.search(reply) or reply.count("「") >= 3):
        tags.append("robotic_template_detected")
    if action != "exact" and ((skill == "social" and len(text) > 95) or (skill == "clarify" and len(text) > 105)):
        tags.append("excessive_length_for_casual_chat")
    if (len(history) >= 2 or prev_reply is not None) and ABSTAIN_RE.search(text) and not ABSTAIN_RE.search(norm(label.get("reference") or "")):
        tags.append("abstain_on_followup_turn")
    prior = prev_reply if prev_reply is not None else (history[-1] if len(history) >= 2 else None)
    if isinstance(prior, str) and norm(prior) and not ABSTAIN_RE.search(text) and text == norm(prior):
        tags.append("consecutive_repeat_detected")
    return tags


def grade(case, reply):
    detail = grade_detail(case, reply)
    return detail["pass"], detail["reason"]
