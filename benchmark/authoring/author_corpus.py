"""Author Chinese benchmark batches in the evaluator account. Each batch has a fresh model session."""
import json
from pathlib import Path
import secrets
import sys
import time
from concurrent.futures import ThreadPoolExecutor

repo = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(repo / "penguin"))
from configure import Client

ROOT=Path.home()/".local/state/penguin-permission-lab/evaluation/chatbot-rsi-scratch/corpus-v1"
PROJECT="chatbot_rsi_scratch_eval"
AGENT="independent_review"
TOKEN=ROOT.parents[1]/"api-token"
SINGLES={
    "social": "闲聊和情绪回应。礼貌、具体、有变化。情境涵盖分享喜悦、感谢、轻微烦恼、告别。回答点到用户说的细节，避免泛心理辅导；开放题。",
    "life": "具体可执行的日常建议，安排、整理、出行准备、选物、居家情境。要照顾两个明示条件，答案允许多种；开放题。",
    "knowledge": "基础科学、地理、语言、日常技术或文化。只写稳定且答案明确的事实问题，给简短作答和可独立核对的事实；不写最新新闻、价格、法律医疗建议或争议知识。要有唯一核心事实。",
    "material": "题面提供简短通知、标签、课表、用品说明等，要求用题内事实选出结果。只写答案唯一的题，避开只回显长句。",
    "math": "常见费用、数量、时刻、重量、距离计算。保证数据充分，算术先独立复核；正确数值带单位，允许中文数字或阿拉伯数字。",
    "format": "文本去重、排序、整理字段或分隔符。必须只输出规定形式，唯一答案。变化结构，别都考去重。reference、alternate 用完全相同的标准输出，或全半角/空白变化。",
    "writing": "自然短消息或改写。由用户指定对象、用途及必须传达的 1–2 件事。标准及另一答案不能复制题面；开放题。",
    "clarify": "确实缺一个关键条件，给出可明确追问的缺项，约一半可列两个可行选项。不要用任何需要查实时资料的情境。",
}
PAIRS={
    "reference": "指代、话题切回、省略式追问。通过换前文指向得到不同答复。可在题中给两条知识事实、方案或说明，末问只说它或那一个。",
    "revision": "确认、备选、改口、撤回。专门做撤回后回到上一个已确认、或明确继续新安排的配对。至少部分多轮掺入另一事项的同类值和助手失误。",
    "constraints": "跨轮保留限制或只更新一个限制。给若干可选方案，每个 A/B 存在唯一满足所有有效限制的选项。更新前后别把另一原有限制丢掉。",
    "clarify": "A 信息够就直接回答，B 缺了决定结果的一项就明确询问，不先替用户选。B 答复最好一句点明缺项，不要求同时说两种方案。",
    "combine": "从不同轮次取数、算钱算时长或同时核对两条材料规则。总价和小计要有语义区分。正确答案明确，单位确定。incompatible 优先只写另一侧最终答案，别把小计当成冲突。",
    "rewrite": "前文有草稿，新要求只改一个信息或明确格式，另一共同事实必须保留。拟稿的两个回答都写实际成稿，关注具体场合、对象和措辞。",
}

# Topic partitions are stored privately; only the finalized public records leave the evaluator account.
TOPICS={
 "development":{
  "social":"通勤、居民楼、同学期末、社区篮球、室友做饭",
  "life":"居家收纳、步行备包、厨房整理、租屋洗衣、复习",
  "knowledge":"物理中的声光、常见计量单位、中国地理、植物入门、汉语字词",
  "material":"图书馆、社区中心、租赁柜台、奶茶菜单、夏令营、公交",
  "math":"朋友分摊、早餐、走路、分装、复印、照相冲洗",
  "format":"通讯录、课堂笔记、图书清单、值日表、车站简称",
  "writing":"亲友便签、同学消息、社团通告、预约改期、家庭分工",
  "clarify":"搬家、交打印件、图书归还、聚餐、拼车",
  "reference":"茶具、修自行车、巴士换乘、寝室灯、社团器材、家庭照片、街区换物、植物园、博物馆书签、备用拖鞋",
  "revision":"排班、录播间、仓库寄存、摄影约拍、排练、派送、室内羽毛球、合唱采音、网球拍、毕业聚餐",
  "constraints":"早餐、野餐布、猫包、整理夹、值班外套、打印讲义、配午餐、窗纱、选托盘、订菜盆",
  "combine":"课程出席、自助打印、涂墙、衣柜挂衣、热水表、接驳车、制衣扣子、烤箱预热、票根、合拼午餐",
  "rewrite":"门卫留言、社区扫除、绿植分享、班级值日、社团竞赛、聚会提醒、快递代领、家庭行程、纸质调查、二手整理",
 },
 "validation":{
  "social":"陶艺课、阳台观景、维修手表、夜班交接、桌游新手",
  "life":"行李换轮、书桌角落、散步绕路、储存画材、隔音整理",
  "knowledge":"人体基础、海洋地理、基础天文、乐理、汉语标点",
  "material":"露天影展、剧场座位、园艺讲座、青年驿站、体育赛事",
  "math":"展柜分装、游泳计程、菜场价牌、墙画测量、手工明信片",
  "format":"展陈编号、颜色代码、合奏曲目、拼图批次、印章名",
  "writing":"街坊选举告示、兼职换班、观演迟到、邻店致谢、维修回执",
  "clarify":"皮具修补、工作坊预约、买窗帘、借餐车、剧场换座",
  "reference":"天文仪器、竹编展、家电标签、剧场寄存",
  "revision":"眼镜维修、展厅导赏、鱼缸上门清洗、旧衣改造",
  "constraints":"钓鱼收纳、双肩背带、展台照明、挑茶叶罐",
  "combine":"拼装相框、植物讲座、浅池水位、硬笔展品",
  "rewrite":"青年剧团换班、印刷店沟通、讲师感谢卡、活动图册",
 },
 "test":{
  "social":"登山路标、寄养动物、社区修鞋、邻里交换雨靴、旅行刊物",
  "life":"带午睡毯、乐谱防潮、整理储值卡、修锅盖、准备洗宠物",
  "knowledge":"天气成因、世界地形、食材与物质、光学器件、中文词义",
  "material":"乡村戏台、爱心柜、设计展、围棋报名、租录音设备",
  "math":"短途坐船、储物费、布艺桌旗、装订唱片套、计件投递",
  "format":"摄影器材标号、宠物用品代码、营地登记、花瓣图案、围棋签",
  "writing":"手作班补课、小戏台巡演、零件返修、志愿活动换入口、客栈留言",
  "clarify":"旧相机租赁、清洁器材、照相馆取稿、借折叠梯、宠物喂食",
  "reference":"唱片版本、渡轮线路、桌游牌面、建模材料",
  "revision":"钢琴调音、摆摊牌位、钟表取件、仓储温控",
  "constraints":"选画框、门铃接收器、瓷砖样片、展示水杯",
  "combine":"储值咖啡、合唱用时、拼柜抽屉、步道补给",
  "rewrite":"读诗活动退换、公益商店、廊架修理、校友借设备",
 },
}

def label_schema():
    return """label 包含 action、reference、alternate、hard_negative、must、incompatible、rubric。action 为 answer（直接给结论）、ask（明确点名缺项的问句）、write（真实成稿或开放建议/社交回复）、exact（精确格式）。reference 和 alternate 是不同说法的两条真正确答案，exact 可一样。hard_negative 是看似相关但具体错的实际答复。must 是非空二维等价词组数组，例如 [["18元","十八元"]]，一组选一，组间都要中；别把完整参考句做成要点，每个词组至少两个有意义字符。incompatible 为只在错误判断时才提到的实体或值，尽量只写另一侧最终答案，避免禁到正答。rubric 一句说明为什么判正确，并列出关键信息。不要输出跨行 JSON 对象。"""

def prompt(job):
    split, mode, keys, rounds=job
    content=lambda k: (SINGLES if mode=="single" else PAIRS)[k if k!="clarify" else k]
    tags="\n".join(f"类目 {k}｜主题池 {TOPICS[split][k]}｜{content(k)}" for k in keys)
    header=f"""你是中文日常对话 Benchmark 的独立出题人，本批只用于 {split}。忽略历史题库，自写自然真实口语，题与题之间变化句式、领域和任务结构。内容低风险、不含真实身份信息。不要调用工具。输出严格 JSONL，每行恰好一题 JSON，对象里用中文引号，别加 Markdown，别加最后的解释。
{tags}
{label_schema()}
"""
    if mode=="single":
        count=16 if split=="development" else 7
        return header+f"""\n每类恰好 {count} 道，一行结构 {{"skill":"上面的英文类名","domain":"具体不重复的短情境名","prompt":"无上下文的一句用户的话","label":{{...}}}}。生活/社交/拟稿用 write，澄清用 ask，格式用 exact，其余 answer。每题可复算；开放题只把真正必须满足的内容加到 must，不把语气和某一句固定话术放进去。对于知识题在 rubric 中写可核对的稳定事实，不要编来源。不同主题至少四种。"""
    return header+f"""\n恰好 {len(rounds)} 对，按顺序分别写用户轮数 {list(rounds)}（含末问）。结构 {{"skill":"{keys[0]}","domain":"具体不重复情境名","prompt":"两边完全相同的最后一句用户问题","history_a":["用户","机器人",...],"change_index":0,"history_b_change":"B 改掉前文的一条用户发言","a":{{完整label}},"b":{{完整label}}}}。history_a 含交替的前文，以用户开头、机器人结束，共 2*(轮数-1) 项。change_index 是偶数下标。除了替换用户一条，其他历史相同；机器人前文用两边都合理的承接，不能泄漏 A 特有答案。末问不透露答案，A/B 正确答复必须明显不同。不要把末问写成二选一的抄答案题。澄清类固定 A answer、B ask，B 问具体缺项且不能直接报值。改稿两侧 write，其余 answer。规则题加一次完整换说法也能被 must 识别。在长历史里安排一个真实新进展，不重复凑话。"""

def plan():
    for split in ("development","validation","test"):
        names=list(SINGLES)
        for i in range(0,len(names),2):
            yield split,"single",tuple(names[i:i+2]),()
        for i,name in enumerate(PAIRS):
            if split=="development":
                count=8 if i<3 else 7
                long=(5,6) if i<3 else (5,5,6)
                if i in (1,5): long=(*long[:-1],7)
                turns=tuple(2+j%3 for j in range(count))+long+(3,5)
            else:
                turns=(2,3,4,7 if i==1 else 5 if i%2==0 else 6,3,5)
            yield split,"pair",(name,),turns

def call_model(job, text, suffix=""):
    split, mode, keys, _=job
    tag=f"{mode}-{'-'.join(keys)}{suffix}"
    output=ROOT/split
    output.mkdir(mode=0o700, parents=True,exist_ok=True)
    empty=output/"empty"
    empty.mkdir(mode=0o700,exist_ok=True)
    destination=output/(tag+".txt")
    if destination.exists() and destination.stat().st_size:
        return
    api=Client("http://localhost:49737",TOKEN)
    route=f"/api/projects/{PROJECT}/agents/{AGENT}/sessions"
    sid=api.call("POST",route,{"provider":"penguin-go","modelId":"gemini-4-argon",
        "client":"cli","workspace":str(empty),"approvalMode":"deny-all","thinkingLevel":"low",
        "sandbox":{"mode":"read-only","network":"none"}})["session"]["sessionId"]
    base=f"/api/sessions/{sid}"
    started=time.monotonic()
    api.call("POST",base+"/tasks",{"input":[{"type":"text","text":text}]})
    while time.monotonic()-started<300:
        events=[m["payload"] for m in api.call("GET",base+"/messages")["messages"] if m.get("payload")]
        if any(e.get("type")=="task_end" for e in events) and api.call("GET",base)["session"]["status"]=="idle":
            break
        time.sleep(3)
    else:
        api.call("POST",base+"/abort",{})
        raise TimeoutError(tag+" did not finish")
    answer="\n".join(e["text"] for e in events if e.get("type")=="text" and e.get("role")=="assistant")
    requests=sum(e.get("type")=="request_begin" for e in events)
    tests=sum(e.get("type")=="tool_call" for e in events)
    if not answer or tests:
        raise ValueError(tag+" did not return task text without tools")
    destination.write_text(answer+"\n",encoding="utf-8")
    (output/(tag+".receipt.json")).write_text(json.dumps({"session":sid,"requests":requests,
              "model":"penguin-go/gemini-4-argon","tool_calls":tests,"seconds":round(time.monotonic()-started,2)}),
              encoding="utf-8")
    print(split, tag, requests, len(answer), round(time.monotonic()-started), flush=True)

def main():
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs=list(plan())
        # A development author never receives validation or test material. Run first calls across all sides.
        jobs=sorted(jobs,key=lambda j:(j[1]!="single",j[2],j[0]))
        results=[pool.submit(call_model,j,prompt(j)) for j in jobs]
        failures=[]
        for job,result in zip(jobs,results):
            try: result.result()
            except Exception as error:
                failures.append((job[:3],str(error)))
        if failures:
            print(json.dumps(failures,ensure_ascii=False),flush=True)
            raise SystemExit(1)

if __name__=="__main__":
    main()
