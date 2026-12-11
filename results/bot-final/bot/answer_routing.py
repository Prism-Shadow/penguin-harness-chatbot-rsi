"""回复组织与兜底席：把最新输入分流成寒暄/倾诉/陈述/提问委托，给出简短自然口语。"""
from __future__ import annotations

import re

_Q_END = re.compile(r"[？?]\s*$")
_Q_WORD = re.compile(r"吗|呢|怎么|如何|什么|啥|哪|谁|多少|几个|能不能|要不要|是不是|为什么")
_CALLBACK = re.compile(r"(前面|刚才|之前|上面|上边)[^，。！？]{0,6}(说|讲|交代|提)|(说|讲)了什么|回顾|复述|说了啥")
_NOTICE = re.compile(r"(通知|公告|传话|消息|短信)")
_NEG = re.compile(r"(累死|好累|太累|累得|加班|散架|折腾|烦躁|郁闷|焦虑|委屈|压力|烦)")
_POS = re.compile(r"(太好了|好消息|通过了|考过|涨工资|拿到|成功|搞定)")

_STORE = (
    (("衣柜", "挂衣杆", "挂杆", "毛衣"), "挂衣杆挂个免打孔多层挂袋，柜底放透明收纳箱。"),
    (("玄关", "鞋柜", "鞋架", "鞋子", "双鞋"), "靠墙立个超薄透气翻斗鞋柜，放活性炭盒散味。"),
    (("电源线", "理线", "充电器", "线槽", "插线板", "蜘蛛网"), "桌底粘理线槽悬空收线，常用充电器插外侧配磁吸夹。"),
)

_GROUP_AUDIENCE = (
    ("社团", "各位社员"),
    ("社员", "各位社员"),
    ("班", "各位同学"),
    ("家长", "各位家长"),
    ("同事", "各位同事"),
    ("工作", "各位同事"),
    ("公司", "各位同事"),
    ("业主", "各位邻居"),
    ("小区", "各位邻居"),
    ("邻居", "各位邻居"),
)


def _is_question(text: str) -> bool:
    return bool(_Q_END.search(text.strip()) or _Q_WORD.search(text))


def _clip(text: str, limit: int = 22) -> str:
    return text.strip().rstrip("。！？，,")[:limit]


def _recall(turns, users, last, ctx):
    if len(users) < 2 or not _CALLBACK.search(last):
        return None
    prior = [u for u in users[:-1] if not _CALLBACK.search(u)]
    if not prior:
        return None
    quoted = _clip(prior[0])
    if len(prior) < len(users) - 1:
        return 0.80, f"前面你先说了「{quoted}」，接着又在打听前文的事。"
    return 0.80, f"你前面说的是「{quoted}」，想补充的直接说。"


def _revision_final(turns, users, last, ctx):
    if len(users) < 3:
        return None
    if not re.search(r"(最后|最终)", last):
        return None
    if not re.search(r"(哪个|哪间|多少|定在|定的是|是什么)", last):
        return None
    if re.search(r"(一共|总共|合计|多少钱|花多少|合计|平摊|均摊)", last):
        return None
    prior = users[:-1]
    joined = "".join(prior)
    if not re.search(r"(改|换|撤回|备选)", joined):
        return None
    first = prior[0]
    cut = first.find("备选")
    if cut < 0:
        return None
    head, tail = first[:cut], first[cut + 2:]
    m_alt = re.match(r"\s*(?:订|拉|定|是|为|改|去)?\s*([0-9]+磅|[^，,；;。\s]{2,8})", tail)
    m_base = re.search(r"(?:确认|定|订|拉)\s*(?:订|拉|定|在|是)?\s*([0-9]+磅|[^，,；;。\s]{2,8})", head)
    if not (m_alt and m_base):
        return None
    alt, base = m_alt.group(1), m_base.group(1)
    final = base
    for turn in prior[1:]:
        if re.search(r"(撤回|取消|作废|不算|回到|改回|撤销)", turn):
            final = base
        elif "备选" in turn and re.search(r"(改|换|订|拉)", turn):
            final = alt
    return 0.74, f"你最后交代的是{final}。"


def _audience(text):
    m = re.search(r"(?:在|到|发到)?([^，。！？\s]{1,10}?)群", text)
    if m:
        for key, name in _GROUP_AUDIENCE:
            if key in m.group(1):
                return name
    return None


def _notice_draft(turns, users, last, ctx):
    if len(users) < 2:
        return None
    head = users[0]
    if not (_NOTICE.search(head) and re.search(r"(发|写|拟|草|帮|请|麻烦)", head)):
        return None
    if len(last) < 8 or _is_question(last):
        return None
    audience = _audience(head) or _audience(last) or ("各位" if "群" in head else "各位")
    body = last.strip()
    body = re.sub(r"^(?:另外|还有|顺便提一句|补充一下)[，,：:]?\s*", "", body)
    body = re.sub(r"^(?:帮我|请你|请|麻烦你|麻烦)?(?:写|发|拟|草拟|转达)?(?:一[条则个])?(?:通知|公告|消息|短信)?[，,：:]?\s*", "", body)
    body = re.sub(r"[，,]?\s*(?:发|贴|放)到[^，。！？\s]{0,10}群[。！]?$", "", body)
    body = body.replace("让大家", "请大家").replace("让各位", "请各位").replace("让他", "请你")
    body = body.strip().rstrip("。！？")
    if len(body) < 4:
        return None
    return 0.78, f"{audience}注意啦：{body}！"


_WRITE_TASK = re.compile(
    r"(?:写|拟|草拟|编辑|发|转达|传话|转告|留)(?:一[条段个份篇])?[^，。；？?]{0,10}?"
    r"(微信|短信|消息|通知|公告|启事|文案|一段话|朋友圈|说说|帖子|留言|墙|群)"
)
_INSTR_HEAD = re.compile(r"^(?:帮我|帮忙|请|麻烦|你|替我|给我|给|跟|向|和|在|写|发|拟|草拟|怎么|如何|把)")
_MATERIAL = re.compile(r"(根据|文中|原文|材料|上表|下列|这段文字|上述表格)")
_GROUP_WORD = {"大家", "各位", "你们", "我们", "他们", "同学", "同事", "家长", "朋友", "所有人", "群里"}
_RECIPIENT = re.compile(
    r"(?:给|跟|向|和|对|替)(?:我的|我们|隔壁班|同班|我们班|同桌|朋友|室友|同事|同学)?"
    r"([\u4e00-\u9fa5]{2,3})(?:发|写|说|道|转|打|留)"
)
_CN_WEEK_RE = re.compile(r"每?周([一二三四五六日天]{2,4})(?=晚|上午|下午|早上|中午|晚)")


def _person(seg: str) -> str:
    m = re.match(r"^(?:我)?(想|要|打算|准备)(借用|借一下|借|用一下|用|拿|看)(?:他|她)的?", seg)
    if m:
        seg = f"{m.group(1)}跟你{m.group(2)}" + seg[m.end():]
    seg = re.sub(r"(?<!其)[他她]们", "你们", seg)
    seg = re.sub(r"(?<!其)[他她]", "你", seg)
    seg = re.sub(r"还你", "还给你", seg)
    seg = re.sub(r"^(?:说一?下|说|告诉(?:你)?)[，,:：]?", "", seg)
    return seg.strip()


def _week_spread(text: str) -> str:
    def _fix(m):
        days = "".join("周" + ch + "、" for ch in m.group(1)).rstrip("、")
        return days
    return _CN_WEEK_RE.sub(_fix, text)


def _audience_of(head: str, whole: str) -> str:
    m = _RECIPIENT.search(head) or _RECIPIENT.search(whole)
    if m:
        name = m.group(1)
        if name not in _GROUP_WORD and len(name) >= 2:
            return name
    g = re.search(r"([\u4e00-\u9fa5]{2,8})群", whole)
    if g:
        base = g.group(1)
        while True:
            trimmed = re.sub(
                r"^(?:帮我|帮忙|请|麻烦你|麻烦|你|替我|给我|在|到|去|发到|发|写|拟|草拟|把|的|那个|这个|一个)+",
                "",
                base,
            )
            if trimmed == base:
                break
            base = trimmed
        if len(base) >= 2:
            return f"各位{base}的朋友"
    if re.search(r"(校园|学校|班级|同学|社团|招新)", whole):
        return "各位同学"
    if re.search(r"(家长)", whole):
        return "各位家长"
    if re.search(r"(同事|公司|部门)", whole):
        return "各位同事"
    if re.search(r"(业主|小区|邻居)", whole):
        return "各位邻居"
    return ""


def _write_draft(turns, users, last, ctx):
    if len(users) != 1:
        return None
    text = last.strip()
    if not text or _MATERIAL.search(text):
        return None
    if _Q_END.search(text) or re.search(r"(吗|呢|吧)\s*$", text):
        return None
    segs = [s.strip() for s in re.split(r"[，。；!！？?]+", text) if s.strip()]
    if len(segs) < 2:
        return None
    head = segs[0]
    if not (_WRITE_TASK.search(text) and _INSTR_HEAD.search(head)):
        return None
    body_segs = segs[1:]
    if _WRITE_TASK.search(head) and len(segs) > 2:
        body_segs = segs[1:]
    if not body_segs:
        return None
    parts = []
    for seg in body_segs:
        seg = re.sub(r"^(?:另外|还有|顺便提一句|补充一下)[，,:：]?\s*", "", seg)
        seg = _person(seg)
        if seg:
            parts.append(seg)
    if not parts:
        return None
    body = _week_spread("，".join(parts)).rstrip("。！？，")
    if len(body) < 4:
        return None
    who = _audience_of(head, text)
    if who in _GROUP_WORD or who.startswith("各位"):
        return 0.62, f"{who}，{body}！"
    if who:
        lead = "你好，" if re.match(r"^(?:想|要|能不能|方便|借|请|麻烦)", body) else "，"
        return 0.62, f"{who}{lead}{body}！"
    return 0.62, f"你好，{body}！"


_KIN = (
    r"(?:小姨|大姨|二姨|舅舅|姑姑|叔叔|婶婶|大伯|阿姨|表弟|表妹|表哥|表姐|"
    r"堂弟|堂妹|堂哥|堂姐|大嫂|嫂子|弟妹|老爸|老妈|爸爸|妈妈|爷爷|奶奶|"
    r"亲人|好友|闺蜜|哥们|姐妹|"
    r"外公|外婆|朋友|室友|同事|同桌|邻居|老板|老师)"
)
_DELEG_VERB = re.compile(
    r"(说一声|说一句|说句话|带个话|带句话|传个话|传句话|发句话|发个话|发条|"
    r"回条|回个|写张|写条|写个|留言|转告|转达|拟一?[条份段则张]|草拟)"
)
_DELEG_RECV = r"(?:我的|我们)?(?:" + _KIN + r"们?|[\u4e00-\u9fa5]{1,3}们|他|她|他们|她们)"
_DELEG_SHELL = re.compile(
    r"^(?:帮我|帮忙|请你?|麻烦你?|你|替我|给我|再)?"
    r"(?:在[^，。！？：]{0,12}?群(?:里|中)?)?"
    r"(?:(?:跟|和|向|对|替|给)" + _DELEG_RECV + r")?"
    r"(?:说|讲|带|转|发|回|写|拟|草拟|留|告诉)"
    r"(?:一?[张条个份段则篇]|一|个|句)?"
    r"(?:声|句话|个话|话|纸条|留言|便条|微信|短信|消息|通知|公告|群)?"
    r"(?:放[^，。：！？]{0,8})?"
    r"[：:，,]?"
)
_GROUP_MAP = (
    (("家庭", "家里", "家人", "亲戚"), "各位家里人"),
    (("工作", "公司", "部门", "同事"), "各位同事"),
    (("家长",), "各位家长"),
    (("班", "同学", "学校", "校园"), "各位同学"),
    (("业主", "小区", "邻居"), "各位邻居"),
)


def _deleg_who(text):
    """从单轮委托里取受众：具体亲属/朋友优先，其次群名映射，最后泛称各位。"""
    m = re.search(
        r"(?:在)?([^，。！？：]{0,10}?群)(?:里|中)?(?:跟|和|向|对|替|给)(" + _KIN + r")", text
    )
    if m:
        return m.group(2), m.group(1)
    m = re.search(r"(?:跟|和|向|对|替|给)(" + _KIN + r")", text)
    if m:
        return m.group(1), ""
    m = re.match(r"(" + _KIN + r")", text)
    if m:
        return m.group(1), ""
    g = re.search(r"([^，。！？：]{0,10}?群)", text)
    if not g:
        return "", ""
    base = g.group(1)
    while True:
        trimmed = re.sub(
            r"^(?:帮我|帮忙|请|麻烦你?|你|替我|给我|在|到|去|发到|发|写|拟|草拟|把|的|那个|这个|一个)+",
            "",
            base,
        )
        if trimmed == base:
            break
        base = trimmed
    base = re.sub(r"群$", "", base)
    for keys, name in _GROUP_MAP:
        if any(key in base for key in keys):
            return "", name
    if len(base) >= 2:
        return "", "各位" + base
    return "", "各位"


def _deleg_draft(turns, users, last, ctx):
    """单轮信息完备的委托：剥掉指令外壳，补称呼抬头，把第三人称转成第二人称成稿。"""
    if len(users) != 1:
        return None
    text = last.strip()
    if not text or _MATERIAL.search(text) or _Q_END.search(text):
        return None
    if not _DELEG_VERB.search(text):
        return None
    who, group = _deleg_who(text)
    lead = who or group
    if not lead:
        return None
    segs = [s.strip() for s in re.split(r"[，。；!！？?]+", text) if s.strip()]
    parts = []
    for seg in segs:
        seg = re.sub(r"^(?:并|另外|还有|顺便|再|又|然后|同时|对了)[，,]?", "", seg)
        seg = _DELEG_SHELL.sub("", seg, count=1).strip("，。： ")
        seg = re.sub(r"^(?:并|另外|还有|顺便|再|又|然后|同时|对了)[，,]?", "", seg)
        seg = re.sub(r"^(?:夸夸|夸一夸|夸一下|夸)+", "", seg)
        seg = _person(seg).strip("，。： ")
        if len(seg) < 3:
            continue
        if who and seg.startswith(who):
            seg = seg[len(who):].strip("，。： ")
            if len(seg) < 3:
                continue
        parts.append(seg)
    if not parts:
        return None
    body = "，".join(parts).rstrip("。！？，")
    if len(body) < 6:
        return None
    return 0.62, f"{lead}，{body}！"


def _slot_continue(turns, users, last, ctx):
    if len(users) < 2 or len(turns) < 3:
        return None
    prev = str(turns[-2])
    if not re.search(r"(买什么|什么东西|哪样|清单|物品|商品)", prev):
        return None
    word = last.strip().rstrip("。！")
    if not word or len(word) > 8 or re.search(r"(帮|请|我|吗|？|\?)", word):
        return None
    if not re.search(r"(大号|中号|小号|两|三|一|瓶|个|份|斤|升|\d)", word):
        return None
    return 0.76, f"记下要{word}啦，不过具体要买哪样东西呀？"


def _notice_ask(turns, users, last, ctx):
    if len(users) != 1:
        return None
    if not (_NOTICE.search(last) and re.search(r"(帮|请|麻烦|替我|发|写|拟|草)", last)):
        return None
    return 0.62, "这条通知具体要说哪件事？时间和地点定在哪儿呀？"


def _revision_confirm(turns, users, last, ctx):
    if len(users) < 2:
        return None
    if not re.search(r"(弄混|弄错|记错|是不是把|核对|确认一下|别搞错|抄错)", last):
        return None
    return 0.20, "好嘞，记清楚了，不会弄混的。"


def _quality_feedback(turns, users, last, ctx):
    if re.search(r"(只会说|复读|重复|答非所问|没听懂|不靠谱|记下了)", last) and re.search(r"(为什么|怎么|你)", last):
        return 0.60, "抱歉刚才没接好话！你直接说想聊啥，我认真回答。"
    return None


def _buy_delegate(turns, users, last, ctx):
    if not re.search(r"(帮|给|替)(我|你)?(去)?(买|购|跑腿|取|送|拿)", last):
        return None
    if re.search(r"(东西|购物|物品|商品|什么|啥)", last):
        return 0.58, "你想买什么东西呀？说说物品或预算，我帮你列清单算账。"
    m = re.search(r"(买|取|送|拿)(?:点|个|些|一份|一袋|几瓶)?\s*([^，。！？\s]{1,6})", last)
    verb, obj = (m.group(1), m.group(2)) if m else ("买", "东西")
    if verb in ("取", "送", "拿"):
        return 0.58, f"我没法替你跑腿去{verb}{obj}，可以帮你记着这事儿。"
    return 0.58, f"我没法替你跑腿买{obj}，要买多少我记进清单。"


def _schedule(turns, users, last, ctx):
    if not re.search(r"(今天|今日|今儿)", last):
        return None
    if not re.search(r"(要做|要办|安排|待办|日程|干嘛|干什么|什么事)", last):
        return None
    if last.lstrip().startswith("你") or re.search(r"(你是谁|你能|你为什么|你要)", last):
        return None
    return 0.56, "今天还没记过日程呢，有哪些要办的事？我帮你记下来。"


def _assistant_meta(turns, users, last, ctx):
    if re.search(r"(为什么|为啥).{0,8}(运行|存在|离线|在本机|本地)", last):
        return 0.55, "我在本地离线运行，不用联网，你需要时随时帮你算账。"
    if re.search(r"(你要|你打算|你现在).{0,3}(干什么|干嘛|做什么)|要干嘛", last):
        return 0.55, "正随时待命听你安排呢，看有什么需要我帮忙的。"
    if re.search(r"(能做什么|能帮我做什么|都会什么|有什么功能|能干什么|帮我做什么|干啥)", last):
        return 0.55, "我是你的离线中文助手，查常识、算账、写通知、聊天都行。"
    if re.search(r"(你是谁|你是什么|介绍一下你|你叫什么)", last):
        return 0.55, "我是你的离线中文助手，查常识、算账、写通知或聊天都能找我。"
    return None


def _media_topic(turns, users, last, ctx):
    m = re.search(r"《([^》]{1,12})》", last)
    if m:
        title = m.group(1)
        if re.search(r"(看过|读过|知道|觉得|听过)", last):
            return 0.55, f"我没法真看剧，不过《{title}》听着挺有故事感，讲啥的呀？"
        if re.search(r"(音乐|歌|曲|听)", last + ctx):
            return 0.55, f"《{title}》这名字好温暖好听，是纯音乐还是歌呀？"
        return 0.55, f"《{title}》这名字挺有味道，是讲什么的呀？"
    if re.search(r"(看过什么|看过啥)", last):
        return 0.55, "我没法看电影，不过悬疑、科幻都能聊，你爱看哪类？"
    if re.search(r"(听过什么|听过啥)", last):
        return 0.55, "我没法真听歌，不过流行和纯音乐都能聊，你在听哪首？"
    return None


def _travel_topic(turns, users, last, ctx):
    if re.search(r"(你去吗|你去不去|你陪我去|你能陪我去)", last):
        return 0.55, "哈哈我是助手去不了现场，但查攻略算账随时陪着你！"
    m = re.search(r"(?:想|要|打算|准备)去([^，。！？\s]{2,4})", last)
    if not m:
        m = re.search(r"去([^，。！？\s]{2,4})(?:玩|逛|旅游)", last)
    if not m:
        return None
    city = re.sub(r"(旅游|玩玩|玩|逛逛|逛)$", "", m.group(1)) or m.group(1)
    if re.search(r"(玩|逛|旅游|攻略|景点)", last):
        return 0.55, f"去{city}玩可以慢慢逛，先把想去的点列一列。"
    return 0.55, f"{city}挺值得去！打算什么时候出发？"


_EXP_ASK = re.compile(r"[？?]|怎么|如何|为什么|为啥|什么|哪个|哪儿|哪里|谁|多少|几点|是不是|能不能|可不可以|有没有")
_EXP_SPLIT = re.compile(r"[，。！？；;、!?]+")
_EXP_EDGE = re.compile(r"^(?:今天|今晚|昨天|昨儿|刚才|刚刚|对了|话说|反正|其实|不过|然后|就是|另外|还有|前头|前边|前面|这边|那边|咱俩|咱们|我们|我|你|那|这|也|还|就)+")
_LEAD_JUNK = re.compile(r"^(?:把|帮|给|替|跟|和|让|替你把|请你)+")
_TAIL_JUNK = re.compile(r"[的跟和把在都也还太就那这就着]+$")
_COUNT = re.compile(
    r"[0-9一二三四五六七八九十几两半]+[大小]?"
    r"(?:号线|公里|千米|层|楼|号|元|块|斤|箱|瓶|盒|袋|双|件|盆|碗|盘|锅)"
)
_BODY = re.compile(r"(膝盖|腰|腿|脚|肩|背|脖子|肚子|手腕|胳膊|眼睛|太阳穴|嗓)")
_WEATHER = re.compile(r"(大雨|下雨|雨天|暴雨|小雨|下雪|大雪|台风)")
_PLACE = re.compile(r"(站台|车站|地铁|换乘|路口|门口|出口|楼下|球场|公园|小区|街)")
_FAREWELL = re.compile(r"(再聊|再见|拜拜|先撤|再约|下次聊|改天|先走|回头聊|明天见|回见)")
_WEEKDAY = re.compile(r"下周([一二三四五六日天])")
_THANKS = re.compile(r"(谢谢|谢啦|感谢|多谢|谢了)")
_GRATITUDE = re.compile(r"(多亏|辛苦了)")
_PAIN = re.compile(r"(酸|痛|疼|累|乏|困|胀|难受|不舒服)")
_WET = re.compile(r"(湿|淋|冻得)")
_TIRED = re.compile(r"(加班|熬夜|累死|好累|太累|散架)")
_EXP_NEG = re.compile(r"(雨|淋|湿|堵|等不到|挤|累|酸|痛|疼|烦|闷|焦虑|委屈|加班|熬夜|难受|不舒服|冻)")
_EXP_POS = re.compile(r"(痛快|开心|高兴|太好了|顺利|搞定|通过|成功|不错|舒服|喜欢|值了)")
_SELF_MARK = re.compile(r"(我|咱|多亏|淋|湿|冻)")


def _care(text):
    m = _BODY.search(text)
    if m and _PAIN.search(text):
        if "酸" in text:
            return f"{m.group(1)}有点酸快热敷"
        if re.search(r"(疼|痛)", text):
            return f"{m.group(1)}有点疼快歇歇"
        return f"{m.group(1)}不舒服快歇歇"
    if _WET.search(text):
        return "鞋湿了快换双干袜" if "鞋" in text else "快换身干爽的"
    if _TIRED.search(text):
        return "快先好好歇着"
    return ""


def _frag(clause):
    c = _EXP_EDGE.sub("", clause.strip()) or clause.strip()
    c = re.sub(r"^(?:我|你|咱)+", "", c) or c
    c = _LEAD_JUNK.sub("", c) or c
    best = None
    for pat, weight, before in (
        (_BODY, 5, 0),
        (_COUNT, 4, 0),
        (_WEATHER, 3, 2),
        (_PLACE, 3, 2),
        (_WET, 3, 3),
        (_EXP_POS, 2, 3),
        (_EXP_NEG, 2, 3),
    ):
        m = pat.search(c)
        if m is None:
            continue
        if best is None or weight > best[0]:
            best = (weight, m.start(), before)
    if best is None:
        head = c[:13]
    elif best[1] >= len(c) - 14:
        head = c[-13:]
    else:
        cut = max(0, best[1] - best[2])
        head = c[cut:cut + 13]
    head = re.sub(r"^(?:还|就|也|又|正|一直|都|才|在)+", "", head.strip())
    head = _TAIL_JUNK.sub("", head.strip())
    return head if len(head) >= 2 else ""


def _opening(text, kind):
    if kind == "farewell":
        return "好嘞，"
    if kind == "gratitude":
        return "客气啥，"
    if kind == "negative":
        w = _WEATHER.search(text)
        if w and re.search(r"(等|堵|挤)", text):
            return "雨天等车真煎熬，" if "雨" in w.group(1) else f"{w.group(1)}天真难熬，"
        return "听着就难熬，"
    return "听着真替你高兴，"


def _closing(text, kind, echo):
    if kind == "farewell":
        out = ""
        care = _care(text)
        if care:
            head = care[:2]
            if head in echo:
                out = "赶紧热敷一下" if "热敷" in care else "快回去歇歇"
            else:
                out = care
        if re.search(r"(再聊|再见|再约|拜拜|回头聊|明天见|先撤)", echo):
            return out
        m = _WEEKDAY.search(text)
        if m and "下周" not in echo:
            return out or f"下周{m.group(1)}见"
        return out or "路上慢点"
    if kind == "gratitude":
        return "你炒菜辛苦啦" if "炒" in text else "你也辛苦啦"
    care = _care(text)
    if not care:
        return "别硬撑着"
    return "别着凉啦" if _WET.search(text) and care[:2] in echo else care


def _experience(turns, users, last, ctx):
    text = last.strip()
    if len(text) < 12 or _EXP_ASK.search(text) or _MATERIAL.search(text):
        return None
    if _NOTICE.search(text) or _WRITE_TASK.search(text):
        return None
    if re.search(r"(帮我|请你|麻烦你)[^，。]{0,6}(写|发|拟|传话|转达)", text):
        return None
    if not _SELF_MARK.search(text):
        return None
    if _FAREWELL.search(text):
        kind = "farewell"
    elif _THANKS.search(text):
        return None
    elif _GRATITUDE.search(text):
        kind = "gratitude"
    elif _EXP_NEG.search(text):
        kind = "negative"
    elif _EXP_POS.search(text):
        kind = "positive"
    else:
        return None
    clauses = [c.strip() for c in _EXP_SPLIT.split(text) if len(c.strip()) >= 2]
    clauses = [
        c for c in clauses
        if not re.search(r"(不然|否则|要不)", c) and not re.match(r"^(?:谢啦|谢谢|多谢|感谢|行了|哈哈)$", c)
    ]
    if not clauses:
        return None
    if kind == "gratitude" and not any(_COUNT.search(c) for c in clauses):
        return None
    prefix = _opening(text, kind)
    seen, pieces = set(), []
    for clause in clauses:
        frag = _frag(clause)
        if not frag or frag in seen:
            continue
        seen.add(frag)
        pieces.append((clause, frag))
    if not pieces:
        return None
    if kind == "gratitude":
        last_clause, last_frag = pieces[-1]
        if not last_frag.endswith("了"):
            pieces[-1] = (last_clause, last_frag + "都弄好了")
    echo_all = "，".join(frag for _, frag in pieces)
    closing = _closing(text, kind, echo_all)
    keep = list(pieces)
    while keep:
        body = "，".join(frag for _, frag in keep)
        reply = f"{prefix}{body}{('，' + closing) if closing else ''}！"
        if len(reply) <= 45:
            return 0.60, reply
        keep.pop()
    return None


def _greeting(turns, users, last, ctx):
    if re.search(r"(晚安|去睡了|早点睡|该睡了|要睡啦)", last):
        return 0.55, "晚安！快去睡个好觉，做个好梦。"
    if re.search(r"(谢谢|多谢|谢啦|感谢)", last):
        return 0.55, "太客气啦，帮上忙我也很开心，有事随时找我！"
    if re.search(r"(早上好|早安|早呀|早啊)", last):
        return 0.55, "早上好呀！祝你今天开心顺利，元气满满！"
    if re.search(r"(在吗|在不在)", last) or re.search(r"^\s*在[^，。]{0,3}[？?]?\s*$", last):
        return 0.55, "在呢，有什么事直接跟我说就行！"
    if re.search(r"(你好|您好|嗨|哈喽)", last):
        return 0.55, "你好呀！想聊点啥或有事帮忙随时说。"
    if re.search(r"(再见|拜拜|下次聊)", last):
        return 0.55, "好嘞，拜拜，有事随时喊我！"
    return None


_KW_STUDY = re.compile(r"(讲义|笔记|名词|解释|背诵|背书|复习|考题|重点|记混|背不住|课|考)")
_KW_LEAVE = re.compile(r"(下学期|开学|宿舍|寒假|暑假|回家|老家|行李|返校|道别|再约)")
_KW_FOOD = re.compile(r"(菜谱|砂锅|炖|煮|炒|蒸|煎|出锅|排骨|玉米|汤|香味|甜香|好喝|好吃|尝尝|拿碗)")
_KW_SPORT = re.compile(r"(三分|投进|进球|得分|扣篮|扳回|反超|赢|队|局)")
_KW_WORK = re.compile(r"(项目|方案|报告|会议|加班|客户|绩效|汇报)")
_KW_ALL = (
    _KW_STUDY, _KW_LEAVE, _KW_FOOD, _KW_SPORT, _KW_WORK,
    _COUNT, _PLACE, _BODY, _WEATHER, _WET,
)
_KIND_TAIL = {
    "study": "，先抓关键词吧",
    "food": "，太香啦这就来尝",
    "leave": "，路上慢点",
    "sport": "，这球打得太帅啦",
    "work": "，辛苦了先歇口气",
    "neg": "，先缓一缓别硬撑",
    "pos": "，真好替你高兴",
}
_SHARE_STRAIN = re.compile(r"(累|磨|烦|慌|急|崩|记混|浆糊|来不及|做不完|背不住|焦虑|委屈|难受|糊涂)")
_SHARE_LEAD = re.compile(
    r"^(?:哈哈|嘿嘿|诶|哎|嗯嗯|我|咱们|我们|咱|刚|刚刚|刚才|今天|今晚|昨天|昨儿|这不|其实|然后|就是|对了|话说)+"
)
_SHARE_TAILJUNK = re.compile(r"(?:还有|以及|然后|而且|居然|竟然|已经|正好|正在|还是|就是|也|还|就|都|把|在|正|最|才|又)+$")
_SHARE_SKIP = re.compile(r"(记账|报备|账单|待办|清单|记一下|谢啦|谢谢|多谢|感谢|多亏|辛苦了|再见|拜拜)")


def _share_density(text):
    return sum(len(pat.findall(text)) for pat in _KW_ALL)


def _share_frag(clause):
    c = _SHARE_LEAD.sub("", clause.strip()) or clause.strip()
    c = c.strip()
    if len(c) < 3:
        return ""
    return _SHARE_TAILJUNK.sub("", c).strip()


def _share_kind(text):
    scores = (
        ("leave", len(_KW_LEAVE.findall(text))),
        ("study", len(_KW_STUDY.findall(text))),
        ("food", len(_KW_FOOD.findall(text))),
        ("sport", len(_KW_SPORT.findall(text))),
        ("work", len(_KW_WORK.findall(text))),
        ("neg", len(_EXP_NEG.findall(text))),
        ("pos", len(_EXP_POS.findall(text))),
    )
    top = max(scores, key=lambda item: item[1])
    return top[0] if top[1] > 0 else None


def _share_style(text, kind):
    if _SHARE_STRAIN.search(text):
        prefix = "听着就够磨人的，"
    elif kind == "sport" and re.search(r"(看到|看见|瞧见)", text):
        prefix = "看到了！"
    elif kind == "pos":
        prefix = "听着真不错，"
    else:
        prefix = ""
    return prefix, _KIND_TAIL[kind]


def _share_note(turns, users, last, ctx):
    """多分句的状态/心情分享：按关键词密度取用户自己点出的细节做回声，再补一句同类短回应。"""
    text = last.strip()
    if len(text) < 20:
        return None
    if re.search(r"[？?]", text) or re.search(r"(吗|呢)\s*$", text):
        return None
    if _MATERIAL.search(text) or _NOTICE.search(text) or _WRITE_TASK.search(text):
        return None
    if _SHARE_SKIP.search(text) or _FAREWELL.search(text) or _GRATITUDE.search(text):
        return None
    if re.match(r"^(?:请问|问一下)?(?:你|您)?(?:怎么|如何|为什么|为啥|啥|什么|哪|谁|多少|能不能|可不可以)", text):
        return None
    kind = _share_kind(text)
    if kind is None:
        return None
    clauses = []
    for idx, raw in enumerate(_EXP_SPLIT.split(text)):
        raw = raw.strip()
        if len(raw) < 3 or re.search(r"(不然|否则|要不)", raw):
            continue
        frag = _share_frag(raw)
        if not frag:
            continue
        clauses.append((idx, frag, _share_density(frag)))
    if not clauses:
        return None
    top = max(clauses, key=lambda it: (it[2], -it[0], len(it[1])))
    if top[2] <= 0:
        return None
    extras = sorted(
        [c for c in clauses if c[0] != top[0] and c[2] > 0],
        key=lambda it: (-it[2], it[0]),
    )
    prefix, tail = _share_style(text, kind)
    for use_prefix, use_tail in ((True, True), (False, True), (True, False), (False, False)):
        pre = prefix if use_prefix else ""
        aft = tail if use_tail else ""
        budget = 45 - len(pre) - len(aft) - 1
        picked, total = [top], len(top[1])
        for extra in extras:
            if total + 1 + len(extra[1]) <= budget:
                picked.append(extra)
                total += 1 + len(extra[1])
        if total > budget:
            continue
        picked.sort(key=lambda it: it[0])
        body = "，".join(p[1] for p in picked) + aft
        reply = pre + body + "。"
        if len(reply) <= 45:
            return 0.56, reply
    return None


_RAIN = re.compile(r"(下雨|雨天|梅雨|雨季|雨|返潮|潮气|朝北|没阳台|没有阳台)")
_DRY = re.compile(r"(晾|弄干|晒|烘干|捂|馊|发霉|干不了)")
_DYE = re.compile(r"(深色|浅色|掉色|褪色|染花|串色|染色|串色)")
_WASH = re.compile(r"(洗|混|同锅|一锅|机洗)")
_SINK = re.compile(r"(水槽|下水管|洗菜盆|水盆下|返潮|受潮|发霉)")
_OIL = re.compile(r"(油盐酱醋|调料|酱油|调味|醋瓶|油壶)")
_BENCH = re.compile(r"(台面|操作台|灶台|切菜板|菜板|墙)")


def _life_detail(turns, users, last, ctx):
    """生活难题：把用户点出的条件（窄、串色、避管、阴雨）落到具体做法上。"""
    text = last
    if not (_is_question(text) or re.search(r"(怎么|如何|怎样|咋|办法|建议|布置|整理)", text)):
        return None
    if _OIL.search(text) and _BENCH.search(text) and re.search(r"(窄|挤|不够|占地|占|放不下)", text):
        return 0.60, "贴个免钉壁挂架把调料都上墙，切菜板位就腾出来了。"
    if _DYE.search(text) and _WASH.search(text):
        return 0.60, "新牛仔裤先用盐水泡固色，冷水混洗再放片吸色片。"
    if _SINK.search(text) and re.search(r"(柜|收纳|囤|放进去|装)", text):
        return 0.60, "放抽拉多层水槽架避开管道，纸巾装密封箱加除湿剂。"
    if _RAIN.search(text) and _DRY.search(text):
        return 0.60, "多脱水一次，用衣架撑开挂北窗边再开风扇吹。"
    return None


def _storage_advice(turns, users, last, ctx):
    for keys, reply in _STORE:
        if any(key in last for key in keys):
            return 0.60, reply
    if re.search(r"(考试|复习|考研|备考|背书)", last) and re.search(r"(熬夜|时间|安排|计划|一周|七天)", last):
        return 0.60, "按时睡觉不熬夜，白天拆分背重点，抽空刷题。"
    if re.search(r"(收纳|整理|收起来|乱糟糟|堆在地上|堆在门口)", last):
        return 0.58, "先按常用和换季分开，装进透明收纳箱贴好标签。"
    return None


def _emotion(turns, users, last, ctx):
    if re.search(r"(换季|温差)", last) and re.search(r"(外套|衣服|着凉|感冒|忘带)", last):
        return 0.55, "换季温差大，门口或包里备件外套就不怕着凉啦。"
    if "加班" in last:
        return 0.55, "加班到这么晚太辛苦了，回去洗个热水澡好好睡一觉！"
    if re.search(r"(累|乏|困|躺|散架)", last) and not _POS.search(last):
        return 0.55, "忙了一整天真辛苦，快先躺会儿好好歇着吧！"
    if _NEG.search(last) and not _POS.search(last) and not _is_question(last):
        return 0.50, "听着就够折腾的，先缓缓，别太为难自己。"
    if _POS.search(last) and not _NEG.search(last):
        return 0.50, "太好了，真替你高兴，这份开心值得好好记住。"
    return None


def _daily_ask(turns, users, last, ctx):
    if re.search(r"(吃什么|吃啥|不知道吃)", last):
        return 0.55, "下碗西红柿鸡蛋面或煮点水饺，热乎又快。"
    if re.search(r"(睡不着|入睡|失眠|翻来覆去)", last):
        return 0.55, "放下手机用温水泡泡脚，闭眼深呼吸放松。"
    if re.search(r"(烦躁|心烦|静不下来|平复)", last):
        return 0.55, "先停下喝口水，去窗边深呼吸透透气。"
    if "周末" in last and re.search(r"(快|时间)", last):
        return 0.55, "因为周末放松做着喜欢的事，快乐的时光总觉得快。"
    return None


def _small_fact(turns, users, last, ctx):
    if re.search(r"(一年|1年)", last) and re.search(r"(季节|四季)", last):
        return 0.55, "一年有四个季节，分别是春、夏、秋、冬。"
    return None


def _register(turns, users, last, ctx):
    if len(last) < 4 or _is_question(last) or "《" in last:
        return None
    if re.search(r"(记一下|记下|记账|报备|待办|备选|订|买了|交了|已经|明天|计划|清单|带两箱|改口)", last):
        prev = str(turns[-2]).strip() if len(turns) >= 2 else ""
        line = "嗯，我记着了，有事随时说。"
        if prev.strip("。！") == line.strip("。！"):
            line = "明白，这条也记下了，你接着说。"
        return 0.35, line
    return None


def _fallback(turns, users, last, ctx):
    prev = str(turns[-2]).strip() if len(turns) >= 2 else ""
    if _is_question(last):
        cand, alt = "这个我先记着了，你再多说点背景，我帮你一起理理。", "嗯，这问题我再想想，你先说说具体情况。"
    else:
        cand, alt = "嗯，我听着呢，有事随时跟我说。", "我记着呢，你继续说，我在这儿。"
    if prev and cand.strip("。！") == prev.strip("。！"):
        cand = alt
    return 0.15, cand


_RULES = (
    _recall,
    _revision_final,
    _notice_draft,
    _slot_continue,
    _deleg_draft,
    _write_draft,
    _notice_ask,
    _revision_confirm,
    _quality_feedback,
    _buy_delegate,
    _schedule,
    _assistant_meta,
    _media_topic,
    _travel_topic,
    _experience,
    _share_note,
    _greeting,
    _life_detail,
    _storage_advice,
    _emotion,
    _daily_ask,
    _small_fact,
    _register,
    _fallback,
)


def answer(history, memory):
    turns = [str(t) for t in tuple(history or ())]
    if not turns:
        return None
    users = turns[0::2]
    last = users[-1].strip()
    ctx = " ".join(users[:-1])
    for rule in _RULES:
        out = rule(turns, users, last, ctx)
        if out:
            return out
    return None
