"""Offline rule grading for fact, action, format and content coverage."""
import hashlib
import json
import re
import unicodedata


FALLBACKS = ("我还答不上来。能说一下你指的是谁，或者哪个作品、景点吗？",
             "我理解你的感受，有需要可以和我说。你能多说一点吗？")
QUESTION_START = re.compile(r"^(?:请问|能否|能不能|可否|麻烦.*(?:告诉|确认)|请(?:告诉|提供|确认|补充)|还需要(?:知道|确认)|需要先(?:知道|确认))")
QUESTION_END = re.compile(r"(?:吗|呢|哪一个|哪种|选哪项|选哪个|是多少|是几点|几个人)[。！!]?$")
CLAUSES = re.compile(r"(?<=[，。；！？,;!?])|(?=而是|改为|改成|改到|换成|换到|最终用|只用)")
NEGATES_BEFORE = re.compile(r"(?:不是|不要去|不去了|不选|不用|不去|不约|不再|取消了?|撤回了?|排除|放弃|别用|原先的|之前的|原定)(?:把|了|去|选|用|的|在|到|约|订|:|从)*$")
NEGATES_AFTER = re.compile(r"^.{0,3}(?:取消|不用了|不要了|不选|不去|不算|作废|撤回|不合适|不再使用)")
HAN_NUMERALS = "零〇一二两三四五六七八九十百千万亿幺点"
IF_CLAUSE = re.compile(r"^(?:如果|假如|要是|若|倘若)")
RESULT_CLAUSE = re.compile(r"一共|总共|合计|总计|合起来|最后(?:要|还|是|有)|实际(?:要|还|需要|能|有|是)|(?:找|退|补)(?:给|你|回|零)|还(?:差|剩|需)|另一个答案|也可以")


def norm(value):
    return "".join(unicodedata.normalize("NFKC", value).casefold().split())


def key(value):
    return "".join(char for char in norm(value) if char.isalnum())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def positive_hit(clause, alias):
    alias = norm(alias)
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


def grade(case, reply):
    if not isinstance(reply, str) or not norm(reply) or len(reply) > 600:
        return False, "empty_or_excessive"
    text = norm(reply)
    ask = key(case["prompt"])
    if text in {norm(line) for line in FALLBACKS} or key(reply) == ask:
        return False, "fallback_or_echo"
    clauses = [part for part in CLAUSES.split(text) if part]
    questions = [part for part in clauses if asks(part)]
    statements = [part for part in clauses if not asks(part)]
    label = case["label"]
    action = label["action"]
    if action == "exact":
        expected = unicodedata.normalize("NFKC", label["reference"]).strip()
        actual = unicodedata.normalize("NFKC", reply).strip()
        return (True, "exact_format") if expected == actual else (False, "wrong_format_or_value")
    if action == "ask":
        if not questions:
            return False, "expected_targeted_question"
        if hit(unconditional(statements), label["incompatible"]):
            return False, "guesses_before_clarifying"
        scored = questions
    else:
        if action == "answer" and questions:
            return False, "should_answer_directly"
        scored = clauses if action == "write" else statements
        result_clauses = [part for part in scored if RESULT_CLAUSE.search(part)]
        if (case["skill"] in {"combine", "math"} and result_clauses
                and all(hit(result_clauses, group) for group in label["must"])):
            scored = result_clauses
        if hit(scored, label["incompatible"]):
            return False, "conflicting_claim"
    # A sentence with both competing values in the only question is allowed for clarification.
    if not all(hit(scored, group) for group in label["must"]):
        return False, "required_detail_missing"
    return True, "matched"
