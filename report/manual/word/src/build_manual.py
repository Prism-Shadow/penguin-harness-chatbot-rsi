"""Chinese text, instructions and illustrations in lab-manual page order."""

from docx.shared import Mm
from layout import ASSETS, BLOB, FIGURES, MANUAL, REPO, TREE, WORD_ASSETS, Manual


def design(manual):
    # Page 1
    manual.page(
        1,
        "让 AI 写一个能离线聊天的机器人",
        "六个 AI 助手分工改代码。每改一次，就把整套练习题重做一遍。",
    )
    manual.paragraph(
        "试着回答一句话：“去哪儿领，押金多少？”如果不知道对方刚刚借了什么，你也很难答对。这个实验从这样一道聊天题开始。",
        "Cover intro",
    )
    manual.paragraph(
        "你可以先运行写好的机器人，看看它接不接得住追问；也可以用 PenguinHarness 让六个助手从头改一个最初一题都答不对的程序。",
        "Cover intro",
    )
    v = manual.note(
        "实验记录\u3000Chatbot-RSI v1.0"
    )
    v.paragraph_format.space_before = Mm(12)
    # Page 2
    manual.page(
        2,
        "用户改了约定，机器人还能接着聊吗？",
        "试着当一次机器人。用户最后都问“去哪儿领，押金多少？”，你要根据他前面借的物品给出答案。",
    )
    manual.table(
        ["前面的约定", "同一个追问", "应当怎样回答"],
        [
            (
                "借麦克风，领取点是 105 室，押金 120 元。",
                "去哪儿领，押金多少？",
                "去 105 室领麦克风，押金 120 元。",
            ),
            (
                "改借三脚架，领取点是 203 室，押金 50 元。",
                "去哪儿领，押金多少？",
                "去 203 室领三脚架，押金 50 元。",
            ),
        ],
        [57, 39, 48],
    )
    manual.paragraph(
        "把两套地点和金额一起报出来，会让借东西的人不知道该去哪儿。这道题考的是机器人有没有记住最后一次约定。"
    )
    manual.heading("如果它把两件东西答混了")
    manual.step("找错", "先读两段对话，看看是哪一段答错了，是记错物品、房间还是押金。")
    manual.step(
        "改代码", "把错题交给负责这部分的 AI 助手，让它修改读取前文或选择回复的规则。"
    )
    manual.step(
        "重做旧题",
        "让改好的程序把整套练习题重做一遍。若原本答对的题变错，这次改动就撤回。第 17 页有真实例子。",
    )
    manual.reference("查看借用题的原始例子", "report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf")
    # Page 3
    manual.page(
        3,
        "AI 帮忙写代码，写好的机器人可以离线回答",
        "写程序时，AI 读错题、找原因、改 Python。有人负责记住对话条件，有人负责算账或写清单。工作台把这样的 AI 助手称为智能体（Agent）。",
    )
    manual.heading("写好以后，谁在回答？")
    manual.paragraph(
        "本地的 Python 程序先读前面的聊天，再给几条可能的回复打分，选分数最高的一条。把这段程序拷到另一台装有 Python 的电脑上，断网也能用 CPU 回答。"
    )
    manual.table(
        ["你想看什么", "怎么做", "能看到什么"],
        [
            (
                "已经写好的程序",
                "用 Bot.reply(history) 传入前面的聊天。",
                "程序返回一句中文，不需要请求大模型。",
            ),
            (
                "AI 写代码的过程",
                "给六个助手分工，让它们针对答错的练习题改程序。",
                "每次改了哪里、是否留下、答对了多少题。",
            ),
        ],
        [37, 54, 53],
    )
    manual.heading("发布的这次实验")
    manual.paragraph(
        "共派出 34 个写代码的任务，得到 33 次有效提交，最后保留了 32 次修改。开发期间一共问了大模型 260 次。最终版答对了 240 道练习题中的 130 道。"
    )
    manual.links(
        ("离线机器人源码", TREE + "results/bot-final"),
        ("发布实验的逐项结果", BLOB + "results/summary.md"),
    )
    # Page 4
    manual.page(
        4,
        "",
        "三套题各有用途。先用练习题改代码，再用第二套题挑版本，第三套题留到最后打分。",
    )
    manual.table(
        ["题库", "题数", "什么时候打开"],
        [
            (
                "练习题（开发集）",
                "240",
                "用来找错、改代码。每改一次，就把整套练习题重做一遍。",
            ),
            (
                "选版本的题（验证集）",
                "96",
                "停止修改后，让几个版本答题，决定用哪个最终版。",
            ),
            (
                "最后打分的题（测试集）",
                "另有 96",
                "最终版选好后才打开，检验机器人遇到新题能答对多少。",
            ),
        ],
        [49, 28, 67],
    )
    manual.heading("同一个追问，怎样算分？")
    manual.paragraph(
        "以第 2 页的借用题为例，一个追问配两段前文。麦克风和三脚架两侧都答对，这一组才通过。只答对一侧，那一题仍计入答对题数。一个数字数的是题，一个数字数的是组。"
    )
    manual.paragraph(
        "练习题由 120 道单题和 60 组双题组成。另外两套各有 48 道单题和 24 组双题。每套还附 12 道检查，例如换一种问法、加入无关信息，观察程序能否答对。"
    )
    manual.heading("想在源码里找到它怎样读前文？")
    manual.paragraph(
        "history[0::2] 取交替聊天历史中的用户发言。dialogue_state 帮助提取预算、地点等条件，也可以给出回复。机器人比较所有候选回复的分数，再返回得分最高的一条。"
    )
    manual.reference("核对题目构成和判分规则", "docs/benchmark-and-metrics.md")


def preparation(manual):
    # Page 5
    manual.page(
        5,
        "你想试用机器人，还是从头写一个？",
        "试用成品、核对已有分数（L0），只要 Python 和完整仓库。从头重跑写代码的过程（L1），需要额外准备 Linux 和两个账号。如果想自己出题、再做一次评测，选择 L2。",
    )
    manual.table(
        ["准备项", "使用场景与检查方法"],
        [
            (
                "Python 3.10+、Git",
                "确认 Python 版本，并使用支持 SHA-256 仓库的 Git。L0 所需的评分脚本、快照和三套题库均在完整主分支。",
            ),
            (
                "桌面端或终端",
                "桌面读者下载与操作系统匹配的 PenguinHarness，命令行读者使用 Bash。",
            ),
            (
                "Linux / WSL",
                "L1 需要两个普通账号和 Bubblewrap（bwrap），它把程序限制在隔离环境里。Windows 上可用 WSL 运行 Linux 工具。",
            ),
            (
                "模型与授权",
                "L1 的六个编码助手使用 penguin-go/deepseek-flash。重跑前用 penguin --version 记录服务版本，再按第 21–24 页核对沙箱、模型授权和启动条件。",
            ),
            (
                "绘图与排版",
                "重绘需要 Matplotlib、NumPy。重编中英文 PDF 还需 XeLaTeX、ctex 和报告指定字体。",
            ),
        ],
        [44, 100],
    )
    manual.heading("下载时区分两份源码")
    manual.paragraph(
        "试用成品，从主分支（main）下载已发布的程序、题库和报告。要从头重跑，改用 rsi-swarm-v1 标签，也就是仓库标好的起始版本。把成品和答案保存在写代码的助手读不到的地方。"
    )
    manual.links(
        ("下载 PenguinHarness", "https://penguin.ooo/download"),
        ("完整仓库", REPO),
        ("复现环境说明", BLOB + "docs/reproduction-guide.md"),
    )
    # Page 6
    manual.page(
        6,
        "最终版在 96 道测试题里答对 34 道",
        "24 组多轮题里，只有 5 组的两段对话都答对。想先看成绩、试用成品或从头重跑，都可以从这里进入。",
    )
    manual.heading("先看实验结果")
    manual.paragraph(
        "从第 22 轮到最终版，练习题多答对 50 道，测试题多答对 10 道。第 27 页把起点、首次得分、中间版本和最终版放在同一张表上。"
    )
    manual.jump("查看四个版本的完整成绩（第 27 页）", 27)
    manual.heading("再选操作方式")
    manual.bullet(
        "L1 先在终端完成第 20–24 页的准备。在工作台里可以查看输出、请助手解释结果。",
        "桌面端",
    )
    manual.jump("进入桌面步骤（第 7–19 页）", 7)
    manual.bullet(
        "直接复制终端命令。只试成品做第 23 页（L0），从头重跑做第 20–26 页（L1）。",
        "命令行",
    )
    manual.jump("进入命令行步骤（第 20–26 页）", 20)
    manual.jump("直接运行离线示例（第 23 页）", 23)
    manual.note(
        "L0 评分脚本和机器人本身均可离线运行。如果请工作台里的 AI 代为执行，对话本身仍可能调用模型。"
    )
    manual.links(("查看仓库的中文提示词", BLOB + "README.md"))


def desktop_workflow(manual):
    # Page 7
    manual.page(
        7,
        "路径 A\u3000终端操作，桌面端读结果",
        "左栏可以管理智能体和工作区。当前会话用哪个 Agent、在哪个目录执行，看输入框下方的“General Agent”和“临时工作区”两个选择器。",
    )
    manual.picture(
        ASSETS / "workbench.png",
        "图 1\u3000工作台主界面。发送前先确认当前 Agent 和工作区。",
        84,
    )
    manual.step(
        "选择工作区",
        "为本次实验指定可重复打开的目录。发送前核对当前机器和目录。若出现黄色“还没有默认模型”提示，点击“设置默认模型”。",
    )
    manual.step(
        "分清两类输入",
        "“发给工作台助手”框内是自然语言。灰底的 Bash 命令在标明的终端中执行，每条都可单独核对输出。",
    )
    manual.step(
        "查看证据",
        "克隆看仓库路径和提交号，评分看程序输出，正式运行看运行编号（run ID）和逐轮记录。",
    )
    # Page 8
    manual.page(
        8,
        "安装桌面端",
        "进入官方下载页，选择设备对应的系统与架构。安装后打开 PenguinHarness，出现模型引导时可立即配置，也可先进入工作台。",
    )
    manual.picture(
        ASSETS / "download.png", "图 2\u3000官方下载页。按设备选择安装包。", 45
    )
    manual.picture(
        WORD_ASSETS / "first-launch.png",
        "图 3\u3000首次启动的模型引导，可从此处进入配置。",
        50,
    )
    manual.step(
        "完成安装", "按安装器指引启动应用。重新打开后应能看到侧栏和会话输入框。"
    )
    manual.step(
        "确定下一步",
        "需要让 Agent 执行命令时继续配置模型；只在终端做 L0 时可转到第 23 页。",
    )
    manual.links(("打开官方下载页", "https://penguin.ooo/download"))
    # Page 9
    manual.page(
        9,
        "选好聊天用的 AI，再填密钥",
        "先为桌面聊天选好默认模型。API Key 是服务商给你的调用密钥；保存后点“测试连通性”，确认配置生效。",
    )
    manual.picture(
        ASSETS / "default-model.png",
        "图 4\u3000模型库中的 DeepSeek 分组与默认模型。",
        47,
        (40, 101, 920, 369),
    )
    manual.picture(
        WORD_ASSETS / "provider-settings.png",
        "图 5\u3000模型详情示例。API Key 与接口地址使用服务商实际配置。",
        51,
    )
    manual.step(
        "配置桌面对话",
        "打开“模型库”，在所用服务商的分组设置中填写授权信息。点选模型卡（图示为 DeepSeek V4.1 Flash），在详情页点击“测试连通性”。接口地址以服务商提供的值为准。",
    )
    manual.step(
        "核对编码助手",
        "仓库清单引用 penguin-go/deepseek-flash。使用该清单时还须在实际开发服务中完成 Penguin Go 授权，核对模型列表。",
    )
    manual.note(
        "模型 API Key 填在服务商设置中。后文 DEV_TOKEN 指向本机 PenguinHarness 服务的令牌文件；聊天输入框中只需提供文件路径。"
    )
    # Page 10
    manual.page(
        10,
        "选择本机、WSL 或远程 Linux",
        "只想试成品可跳到下一页。从头重跑需要 Linux。WSL 可以让你在 Windows 上运行 Linux 工具；也可以通过 SSH 连接远程 Linux 机器。",
    )
    manual.step(
        "选择机器",
        "本机 Linux 或 WSL 可在相应终端准备目录。远程运行时在“机器管理”添加 SSH 机器，填写主机和用户名，选择本机已有的身份凭据并测试连接。",
    )
    manual.step(
        "核对实际执行位置",
        "让工作台在选定机器执行下列只读命令。对照主机名、用户名和工作目录，确认后续文件落到预期机器。",
    )
    manual.command(
        r"""hostname
whoami
pwd
python3 --version""",
        "在目标 Linux 终端执行",
    )
    manual.step(
        "验证隔离",
        "为开发与评测各准备一个普通账号，评测主目录由评测账号独占。用开发账号测试 bwrap 是否能把程序限制在指定环境；完整命令见第 21 页。",
    )
    manual.box(
        "发给工作台助手",
        "请显示当前机器、系统账号、工作目录和 Python 版本。指出哪个目录用于公开开发、哪个目录由评测员单独管理。先做连通性检查。",
    )
    # Page 11
    manual.page(
        11,
        "克隆主分支，先体验离线机器人",
        "用操作人员工作区获取完整主分支。这里已包含最终程序与封存题库的公开归档，正式演进时另建隔离的开发工作区。",
    )
    manual.picture(
        WORD_ASSETS / "create-agent.png",
        "图 6\u3000可选的专用会话 Agent。填好名称后仍需点击创建。",
        47,
    )
    manual.box(
        "发给工作台助手",
        "请在操作人员独占的私有目录中克隆 https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi 的 main 分支，回报路径和提交号。运行 python3 -B scripts/reproduce_l0.py，按开发、验证、测试顺序给出 Final 得分。再运行第 23 页的四轮 Python 示例，回传程序实际打印的四条回复。",
    )
    manual.heading("怎样判断已经跑通")
    manual.paragraph(
        "等到工具返回克隆路径、提交号和评分输出。Final 应显示 130/240、31/96、34/96。专用会话 Agent 只是操作入口，六个编码助手在第 13 页注册。"
    )
    manual.paragraph(
        "四轮回答都应由本地 results/bot-final 中的 Bot.reply 生成。每轮把问题和实际回复追加到同一段历史。看第四轮：“想买个超薄鞋柜，怎么跟房东商量？”程序又建议买鞋柜。用户问怎么跟房东开口，它给的却是选鞋柜的建议。"
    )
    # Page 12
    manual.page(
        12,
        "先在终端用几道假题跑一遍",
        "先完成第 20–23 页的准备，再在同一个操作人员 Bash 终端执行第 24 页第 1 步。它会下载两份起始代码，并把假题检查的结果写入 PREFLIGHT 指定的文件。",
    )
    manual.picture(
        ASSETS / "preflight.png",
        "图 7\u3000本次检查返回的实际字段。三组假题中，两侧都答对的组数从 0 到 1，再到 3。",
        59,
    )
    manual.box(
        "把假题检查的输出发给工作台助手",
        "请根据我贴出的终端输出，说明工具是否就绪、三组假题分别通过了几组，以及改错原来答对的题或重复开测时发生了什么。",
    )
    manual.paragraph(
        "ready 为 true 表示工具和题库检查通过。预检还会验证答错旧题的改动被拦住、测试题无法重复打开。真实账号和评测文件由第 14 页另行检查。"
    )
    manual.reference("查看假数据全链路测试", "controller/preflight_chain.py")
    # Page 13
    manual.page(
        13,
        "把写代码和打分放在两个账号里",
        "改代码时只能看练习题。另外两套题交给打分账号保管，每套各有一份主文件和一份附加检查文件，共四份。",
    )
    manual.step(
        "隔离目录",
        "把四个文件放入评测主目录中的专用目录。目录权限为 0700，文件为 0600，由评测账号拥有。开发账号应无法列出目录或读取这些文件。",
    )
    manual.step(
        "检查工作区边界",
        "使用独立的浅克隆标签副本。归档主分支、答案、报告及能取回这些材料的本地路径均应处于编码助手的可见范围之外。",
    )
    manual.step(
        "给开发助手分工",
        "以开发账号运行 penguin/configure.py development，核对服务地址、令牌文件和工作区后用 --apply 写入。对应命令在第 24 页。",
    )
    manual.table(
        ["编码助手", "负责内容", "编码助手", "负责内容"],
        [
            ("dialogue_state", "提取状态、答题", "answer_routing", "默认接话"),
            ("followup", "承接追问", "knowledge", "常识问答"),
            ("reasoning", "计算推理", "formatting", "格式拟稿"),
        ],
        [36, 32, 42, 34],
    )
    manual.note(
        "注册后看输出，六个编码助手的 model_listed、credential_configured、native_skill_installed、native_memory_ready 应均为 true。脚本会安装 dialogue-autoresearch-rsi 技能。MEMORY.md 缺失时才初始化；以前写下的笔记会保留。另外还有一个可选的公开评审助手。"
    )
    manual.reference("查看角色注册清单", "penguin/projects.json")
    # Page 14
    manual.page(
        14,
        "检查程序能否启动、谁能读评测题",
        "完成第 13 页的评测文件准备和助手注册后，用同一组账号、目录和运行编号检查能否启动。",
    )
    manual.box(
        "操作人员在终端检查",
        "执行第 24 页第 3 步定义的 launch_lab --check-only。函数已带 sudo，并传入账号、源码、运行目录、令牌路径、预检结果文件和运行编号。保留设置，启动时继续用这个终端。",
    )
    manual.box(
        "检查输出中的两个字段",
        '{ "started": false, "sealed_permissions_and_hashes_checked": 4 }',
        True,
    )
    manual.paragraph(
        "程序还没启动，四份评测文件都检查通过了。开发账号读不到它们，打分账号已核对每份文件的指纹。另按第 23 页检查归档原件的访问权限。"
    )
    manual.heading("如果只检查到 0 份文件")
    manual.paragraph(
        "先看是否启用了 --development-only。该模式只练习公开开发流程。要做独立盲测，补齐评测目录与单独保管的评测文件，按完整模式重新检查。"
    )
    manual.reference("查看启动器的检查条件", "controller/launch_wsl.py")
    # Page 15
    manual.page(
        15,
        "从一题都答不对的版本开始改（B0）",
        "确认第 14 页的检查通过，再核对模型、请求预算和运行编号。由操作人员在终端启动；程序会把答错的练习题分给六个助手。",
    )
    manual.box(
        "操作人员在完成检查的同一终端执行",
        r"""launch_lab --start-real
沿用第 14 页检查过的设置和运行编号。保持终端开启，按第 16 页在另一个终端查进度。""",
    )
    manual.heading("观察两个阶段")
    manual.step(
        "先争取答对第一道题",
        "从 0 分的 B0 开始，第一次答对练习题的版本叫 B1。系统最多派两个任务、共问 AI 16 次。如果仍然没有答对，就在这里结束。",
    )
    manual.step(
        "再让几个助手同时改",
        "每项任务最多问 AI 8 次。把助手的修改放进最新程序后，要重做整套练习题，确认其他助手刚修好的题也能答对。",
    )
    manual.paragraph(
        "发布的那次实验最多可问 AI 264 次，实际问了 260 次。本手册给新运行的总预算是 256 次，第一次争取答对题的请求也算在内。"
    )
    manual.reference("查看归档运行参数", "results/run-config.json")
    # Page 16
    manual.page(
        16,
        "看每轮改了什么，有没有保留",
        "240 道练习题，机器人每轮答对了多少道？另开操作人员终端，按第 25 页填好本次的目录和运行编号。用 sudo runuser 以开发账号读取它自己的目录。",
    )
    manual.table(
        ["打开哪份证据", "读什么"],
        [
            ("PLAN.md", "这一轮由哪个助手负责、要处理什么问题、接下来如何推进。"),
            ("results.tsv", "记录负责的助手、处理结果、通过数与当轮请求数。"),
            (
                "round-*.json",
                "新运行的文件直接在运行目录根部。公开归档放在 results/rounds/。",
            ),
            (
                "lane-notes/、agent-memory/",
                "读对应助手的反馈，或打开 agent-memory/ 下它的 user/MEMORY.md，看以前试过什么。",
            ),
        ],
        [59, 85],
    )
    manual.box(
        "把第 25 页查到的结果发给工作台助手",
        "请根据我贴出的输出，说明刚完成哪项任务、谁负责、改动是否留下、已用多少次模型请求，以及现在答对多少道练习题。",
    )
    manual.picture(
        FIGURES / "fig3_trajectory_zh.pdf",
        "图 8\u3000按轮次看归档得分，开发时只展示公开题结果。",
        61,
    )
    manual.note(
        "绘图数据与正式账本的提交标识不一致。按轮次对照得分；核对提交用 results.tsv，最终锁定标识见 summary.json 的 sealed_evaluation.final_lock。"
    )
    # Page 17
    manual.page(
        17,
        "多答对 5 道，为什么这次改动还是被撤回了？",
        "在操作人员的归档工作区复盘 R06、R09，或等新运行结束后再读案例。演进期间将归档材料留在编码助手的工作区之外。",
    )
    manual.table(
        ["证据", "R06 的实际情况"],
        [
            ("改动", "knowledge 助手扩展了常识问答的匹配范围。"),
            ("新答对", "5 道开发题。"),
            (
                "旧题回退",
                "“最后七天怎么排复习”被解释成星期知识，答成“一个星期有七天，从星期一到星期日。”",
            ),
            ("处理", "1 道原本答对的题变错，控制器退回这次修改。已保留版本继续服务。"),
        ],
        [34, 110],
    )
    manual.heading("第 9 轮怎样保住旧题")
    manual.paragraph(
        "沿着 knowledge 助手的记录找到 R09。它把识别常识问题的条件写得更具体，又多答对 5 道，原来答对的题也都保住了。对照两轮时，要确认命中的模块、旧答案和新答案。"
    )
    manual.box(
        "发给工作台助手",
        "请并排读取 R06、R09 的归档记录。用一道旧题解释 R06 被退回的原因，再用 R09 的新增通过数与旧题回退数说明后一次为什么能保留。",
    )
    manual.links(
        ("R06 退回记录", BLOB + "results/rounds/round-06.json"),
        ("R09 合入记录", BLOB + "results/rounds/round-09.json"),
    )
    # Page 18
    manual.page(
        18,
        "选好最终版，再打开测试题打分",
        "开发结束后，启动器会把候选版本交给评测账号。只有评测账号和具备相应权限的操作人员能读取这边的运行目录。",
    )
    manual.step(
        "冻结候选",
        "确认优化器已空闲，开发端写出 handoff.json；启动器校验冻结摘要，将其交给评测端。",
    )
    manual.step(
        "验证集选模",
        "先确认新版本保住了 B1 已经答对的验证题和附加题，再优先比较有几组的两段对话都答对。发布的最终版在验证集有 4/24 组两侧都对。没有合格版本，就保留 B1。",
    )
    manual.step(
        "独立测试",
        "锁定后对 96 道测试题和 12 道附加题执行一次测试。版本号和成绩分别记在 final-lock.json、test-summary.json。",
    )
    manual.box(
        "操作人员读取，再让工作台助手解释",
        "按第 26 页用 sudo 运行 report_run.py，传入同一次运行的开发和评测目录。把版本号、验证和测试的通过数、附加题的得分摘要贴给助手。",
    )
    manual.paragraph(
        "发布版 dfa1e66d6036 的验证成绩是 31/96，测试成绩是 34/96，命中 70/146 个给分要点。新运行的成绩以本次目录为准。"
    )
    manual.reference("查看独立交接流程", "docs/penguin-setup-and-handoff.md")
    # Page 19
    manual.page(
        19,
        "重建发布版报告，或记下这次成绩",
        "发布版已有各轮补测数据。新运行只使用本次保存的开发记录和评测结果。下面两种请求按用途选一条。",
    )
    manual.box(
        "给工作台助手的两种请求",
        r"""发布版：请用 report/trajectory_full.json 解释第 22 轮到最终版的变化。这些中间成绩是实验结束后补测的。
新运行：请用我给出的运行编号和本次结果写报告。只有本次中间版本也有评分时，才比较中间成绩。""",
    )
    manual.table(
        ["图组", "读图时回答的问题"],
        [
            ("报告图 1–2\u3000流程与题库", "开发和评测怎样隔离？哪些题构成一组？"),
            (
                "报告图 3–5\u3000轨迹与拟合",
                "公开题和新题是否同步改善？哪些能力对换种问法敏感？",
            ),
            (
                "报告图 6–7\u3000成对题、助手与案例",
                "同题两侧能否同时通过？进步来自哪些修改？",
            ),
        ],
        [63, 81],
    )
    manual.paragraph(
        "用第 26 页的命令可以重建发布版报告，中英文 PDF 各 5 页。新运行在选好最终版后，才能另行补测中间版本。"
    )
    manual.picture(
        FIGURES / "fig4_fitting_regime_zh.pdf",
        "图 9\u3000归档实验的误差与差距曲线，与第 27 页的里程碑分数对照阅读。",
        61,
    )
    manual.links(
        ("图表构建脚本", BLOB + "report/make_figures.py"),
        ("归档中文报告", BLOB + "report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf"),
    )


def command_line_workflow(manual):
    # Page 20
    manual.page(
        20,
        "路径 B\u3000服务器命令行",
        "试用成品可以直接到第 23 页。两条 L1 路线都从本页准备两个账号，然后按第 21–24 页设置工具、模型、源码和目录。",
    )
    manual.table(
        ["执行者", "工作位置与职责"],
        [
            (
                "操作人员",
                "准备源码和路径、发起启动器、读取归档材料。启动器按指定系统账号运行两个阶段。",
            ),
            (
                "开发账号 OPT_USER",
                "运行开发服务和编码助手，只读公开题，在分配的工作区提交代码。",
            ),
            (
                "评测账号 EVAL_USER",
                "保管独立题库，接收冻结候选，运行用验证题挑选版本与独立测试。",
            ),
        ],
        [47, 97],
    )
    manual.heading("同一组变量贯穿后面的命令")
    manual.paragraph(
        "在操作人员自己的 Bash 终端设置下列变量。操作人员需要 sudo 权限，并使用与开发、评测都不同的账号。以下创建命令适用于 Ubuntu 或 Debian。受管机器可请管理员预先创建账号。"
    )
    manual.command(
        (MANUAL / "examples/accounts.sh").read_text(encoding="utf-8").rstrip("\n"),
        "设置账号与运行编号。账号不存在时才创建",
    )
    manual.note(
        "看到 Account checks passed 再继续。每次新运行换一个编号；恢复中断的运行时沿用原编号。"
    )
    # Page 21
    manual.page(
        21,
        "安装工具，检查程序能在隔离环境里运行",
        "在目标机器上登录开发账号后安装工具。使用示例账号时，操作人员可另开终端运行 sudo -iu rsiopt；第 22 页也用这个账号启动服务。",
    )
    manual.command(
        r"""curl -fsSL https://penguin.ooo/install.sh | sh
penguin --version
python3 --version
git init -q --bare --object-format=sha256 "$(mktemp -d)"
export PATH="$PATH:/usr/sbin"
command -v bwrap runuser""",
        "开发账号终端 · 验证 CLI、Git SHA-256 与基础工具",
    )
    manual.command(
        r"""sudo runuser -u "$OPT_USER" -- bwrap --unshare-all \
  --ro-bind /usr /usr --ro-bind-try /lib /lib \
  --ro-bind-try /lib64 /lib64 /usr/bin/true""",
        "回到操作人员终端 · 以开发账号验证沙箱，预期退出码为 0",
    )
    manual.heading("准备目录与数据边界")
    manual.paragraph(
        "控制器供两方读取，由操作人员管理。将完整归档和启动前检查的结果文件放在操作人员独占的目录，运行目录则分别归开发和评测账号。"
    )
    manual.command(
        r'''ARCHIVE_ROOT="$HOME/chatbot-rsi-private"
install -d -m 0700 "$ARCHIVE_ROOT"
DATA_SOURCE="$ARCHIVE_ROOT/archive"
CONTROL_SOURCE=/opt/chatbot-rsi-control
OPT_SOURCE="$OPT_HOME/chatbot-source"
OPT_RUNS="$OPT_HOME/rsi-runs"
EVAL_RUNS="$EVAL_HOME/rsi-runs"
SEALED="$EVAL_HOME/sealed"
PREFLIGHT="$ARCHIVE_ROOT/$RUN_ID-preflight.json"
sudo install -d -m 0700 -o "$OPT_USER" "$OPT_RUNS"
sudo install -d -m 0700 -o "$EVAL_USER" "$EVAL_RUNS" "$SEALED"''',
        "在操作人员终端设置路径与目录",
    )
    # Page 22
    manual.page(
        22,
        "用一个账号写代码，另一个账号单独打分",
        "在开发账号自己的会话中完成 Penguin Go 授权，选择清单指定的编码模型。先验证服务，再注册角色。",
    )
    manual.command(
        "penguin server --host 127.0.0.1 --port 49736", "开发账号终端，服务保持运行"
    )
    manual.step(
        "核对模型身份",
        "六个编码助手引用 penguin-go/deepseek-flash。第 24 页注册后，在使用同一服务数据目录的开发账号终端运行下面的模型查询。",
    )
    manual.command(
        "penguin config model list --project-id chatbot_rsi_scratch_dev",
        "注册后核对正式开发项目的模型与连接",
    )
    manual.step(
        "确定令牌路径",
        "在实际开发服务的数据目录中找到 api-token。把文件路径赋给操作人员终端的 DEV_TOKEN，开发账号应有读取权限。",
    )
    manual.command(
        r'''read -r -p "开发服务的令牌文件绝对路径: " DEV_TOKEN
sudo runuser -u "$OPT_USER" -- test -r "$DEV_TOKEN"''',
        "在操作人员终端核对令牌文件",
    )
    manual.step(
        "核对沙箱",
        "启用 penguin-bwrap，屏蔽评测主目录以及可绕到宿主文件的 /mnt、/run/WSL 等路径。用假材料验证助手可写分配的工作区，无法读取评测目录。",
    )
    manual.note(
        "选做模型评审时，在评测账号确认 CLI 与 penguin-go/gemini-4-argon 可用，以该账号的授权启动服务，端口为 49737。规则评分直接在评测账号运行。"
    )
    manual.reference("查看开发与评审服务设置", "docs/penguin-setup-and-handoff.md")
    # Page 23
    manual.page(
        23,
        "下载数据并运行 L0 离线复算",
        "本页可单独运行。操作人员在 0700 的私有父目录中下载主分支，开发助手无法读取里面的题库和答案。",
    )
    manual.command(
        r"""REPO=https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi.git
ARCHIVE_ROOT="$HOME/chatbot-rsi-private"
install -d -m 0700 "$ARCHIVE_ROOT"
DATA_SOURCE="$ARCHIVE_ROOT/archive"
git clone --depth 1 --branch main "$REPO" "$DATA_SOURCE"
cd "$DATA_SOURCE"
python3 -B scripts/reproduce_l0.py""",
        "下载并复算 B0、B1、Final",
    )
    manual.heading("运行后应该看到什么")
    manual.paragraph(
        "L0 reproduction passed 表示脚本内的关键分数断言通过。核对 Final 的开发 130/240、验证 31/96、测试 34/96。继续 L1 时，以开发账号验证归档原件不可读。"
    )
    manual.command(
        r'''sudo runuser -u "$OPT_USER" -- test ! -r \
  "$DATA_SOURCE/benchmark/validation.json"''',
        "仅 L1 · 在操作人员终端执行，预期退出码为 0",
    )
    manual.command(
        r"""cd "$DATA_SOURCE/results/bot-final"
python3 -B - <<'PY'
from bot.bot import Bot
bot, history = Bot(), []
for question in ("家里玄关台面老是堆满杂物，看着很烦。",
                 "主要是两双常穿的鞋和钥匙没地方放。",
                 "预算两百以内，还不能打孔，怎么布置？",
                 "想买个超薄鞋柜，怎么跟房东商量？"):
    history.append(question)
    reply = bot.reply(tuple(history))
    history.append(reply)
    print(reply)
PY""",
        "离线对话，四轮共享同一份历史",
    )
    manual.note(
        "局限性示例\u3000首轮推荐翻斗鞋柜，问预算时只说“再多说点背景”，最后再次推荐鞋柜。发布版通过了预先写好的 45 处检查，换一种说法仍可能答偏。"
    )
    # Page 24
    manual.page(
        24,
        "准备起始代码，给助手分工并检查设置",
        "示例用 256 次请求。第 1 步的 ready 只表示工具与题库检查通过。第 2 步检查六个助手已注册并获授权，第 3 步核对账号、目录和封存文件。",
    )
    manual.command(
        r'''REPO=https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi.git
sudo git clone --depth 1 -b "$RSI_TAG" --single-branch \
  "$REPO" "$CONTROL_SOURCE"
sudo runuser -u "$OPT_USER" -- git clone --depth 1 \
  -b "$RSI_TAG" --single-branch "$REPO" "$OPT_SOURCE"
cd "$CONTROL_SOURCE"
export PATH="$PATH:/usr/sbin"
python3 -B controller/setup_repro_env.py
python3 -B controller/preflight_chain.py --out "$PREFLIGHT"''',
        "1\u3000固定两个源码副本，生成假数据启动前检查的结果文件",
    )
    manual.command(
        r"""for f in validation validation-robustness test test-robustness; do
  sudo install -m 0600 -o "$EVAL_USER" \
    "$DATA_SOURCE/benchmark/$f.json" "$SEALED/$f.json"
done
sudo runuser -u "$OPT_USER" -- python3 -B \
  "$OPT_SOURCE/penguin/configure.py" development \
  --server http://127.0.0.1:49736 --token-file "$DEV_TOKEN" \
  --workspace "$OPT_SOURCE" --apply""",
        "2\u3000交给评测账号保管四个文件，并给开发助手分工",
    )
    manual.command(
        (MANUAL / "examples/launch_lab.sh").read_text(encoding="utf-8").rstrip("\n"),
        "3\u3000保留 Bash 函数。预期 started 为 false，封存检查数为 4",
    )
    # Page 25
    manual.page(
        25,
        "启动让助手开始改代码，查看进度",
        "第 24 页检查通过后，在定义了 launch_lab 的同一操作人员 Bash 会话中启动，保持该终端开启。要看进度，另开终端。",
    )
    manual.command("launch_lab --start-real", "正式启动，将使用已配置的模型服务")
    manual.paragraph(
        "要看改了什么、改动有没有留下、还能问 AI 几次，另开操作人员终端，用相同的 OPT_USER、OPT_RUNS、RUN_ID 和 CONTROL_SOURCE 运行下面的查询。"
    )
    manual.command(
        r'''cd "$CONTROL_SOURCE"
sudo runuser -u "$OPT_USER" -- python3 -B controller/main.py \
  observe --run-dir "$OPT_RUNS/$RUN_ID"
sudo runuser -u "$OPT_USER" -- python3 -B \
  controller/report_run.py --run-dir "$OPT_RUNS/$RUN_ID"''',
        "观察会话状态与当前账本",
    )
    manual.heading("开发中断时")
    manual.paragraph(
        "先查看活动会话、最近保存的轮次与请求统计。若仍有任务在运行，按 main.py recover --help 核对所需参数并核对未完成任务的状态。确认开发已中断且评测目录尚未创建后，使用相同 run ID 和参数执行 launch_lab --start-real --resume。若已完成盲测，读取已有结果。"
    )
    manual.heading("选做调度对照")
    manual.paragraph(
        "compare_dispatch.py 的 parallel 模式比较串行与并发，self-check 模式比较启用与关闭提交前自检。先用 --help 核对参数；真实对照另用预算与新目录，分别报告请求数、耗时和得分。"
    )
    manual.reference("查看控制器操作说明", "docs/controller-operations.md")
    # Page 26
    manual.page(
        26,
        "确认最后测的是哪个版本，再打开成绩文件",
        "先确认开发与评测目录用的是同一运行编号。操作人员从终端读取两边的结果，再核对最终版编号和对应分数。",
    )
    manual.command(
        r'''cd "$CONTROL_SOURCE"
sudo python3 -B controller/report_run.py \
  --run-dir "$OPT_RUNS/$RUN_ID" --eval-dir "$EVAL_RUNS/$RUN_ID"''',
        "读取本次运行的开发账本与独立评分",
    )
    manual.paragraph(
        "核对 B1、入围候选和最终锁定标识，记录测试结果对应的 Final。若还未形成 B1，先读开发收束原因；该运行不会进入独立评测。"
    )
    manual.command(
        r"""cd "$DATA_SOURCE"
python3 -B scripts/reproduce_l0.py
python3 -B report/build_reports.py
ls report/Chatbot-RSI-v1.0-Report-*.pdf""",
        "在完整归档重建发布版报告",
    )
    manual.paragraph(
        "构建完成后，report/ 下应能打开 ZH-CN 与 EN 两份 5 页报告；report/figures/ 含七组图的中英文 PDF、SVG。只有绘图依赖时可先运行 python3 -B report/make_figures.py。"
    )
    manual.note(
        "L0 只重算 B0、B1、Final 三个里程碑。新运行的全轨迹需要保留每个中间快照，在最终锁定后另行做回顾性分析。"
    )
    manual.links(
        ("中文技术报告", BLOB + "report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf"),
        ("英文技术报告", BLOB + "report/Chatbot-RSI-v1.0-Report-EN.pdf"),
    )


def results_and_resources(manual):
    # Page 27
    manual.page(
        27,
        "",
        "24 组多轮题里，只有 5 组的两段对话都答对。下表比较同一套题上四个版本的表现。",
    )
    manual.table(
        ["里程碑", "开发通过", "测试通过", "开发率 − 测试率"],
        [
            ("B0", "0/240", "0/96", "0.0 个百分点"),
            ("B1", "1/240", "1/96", "−0.6 个百分点"),
            ("R22", "80/240", "24/96", "8.3 个百分点"),
            ("Final", "130/240", "34/96", "18.8 个百分点"),
        ],
        [31, 33, 30, 50],
    )
    manual.paragraph(
        "最终版用验证题选定，选完才打开测试题。这张表的四版本对比是在实验结束后补测的。最终版验证题答对 31/96，测试题答到 70/146 个给分要点。"
    )
    manual.heading("每个 AI 助手的修改让程序多答对了几道题？")
    manual.table(
        ["编码助手", "收到的任务", "有效提交", "保留提交", "净增通过题"],
        [
            ("answer_routing", "6", "6", "6", "36"),
            ("formatting", "7", "7", "7", "26"),
            ("followup", "7", "7", "7", "23"),
            ("reasoning", "6", "6", "6", "22"),
            ("dialogue_state", "4", "4", "4", "14"),
            ("knowledge", "4", "3", "2", "9"),
        ],
        [37, 26, 26, 26, 29],
    )
    manual.note(
        "按 results.tsv 的保留顺序，把当前版本比上一个保留版多答对的题记给当轮助手，共 130 道。报告图 6b 使用了另一组固定数字。引用每个助手答对的新增题数时，以本表和逐轮记录为准。"
    )
    manual.heading("怎样解释开发与测试的差距")
    manual.paragraph(
        "R22 后两套题都进步，开发集涨得更快，仍有 110 题未过。报告把 14 类能力归为拟合较好 4 类、措辞敏感 6 类、覆盖不足 4 类。"
    )
    manual.links(
        ("查看逐轮提交账本", BLOB + "results/results.tsv"),
        ("核对得分轨迹", BLOB + "report/trajectory_full.json"),
    )
    # Page 28
    manual.page(
        28,
        "",
        "按遇到问题时所在的阶段查找。保留原始输出与 run ID，先核对证据，再决定是否需要重试。",
    )
    manual.table(
        ["遇到的现象", "先检查", "处理方式"],
        [
            (
                "为什么隔离环境启动不了？",
                "开发账号能否执行 bwrap；runuser 是否在 PATH。",
                "在同一账号验证第 21 页命令。补齐 util-linux 或 PATH，修复用户命名空间权限。",
            ),
            (
                "为什么打分文件检查没过？",
                "文件是否属于评测账号，开发账号能否读取，哈希是否匹配。",
                "从完整归档恢复四份文件，核对权限、账号和标签；重新执行只读检查。",
            ),
            (
                "为什么上次检查的结果失效了？",
                "是否在预检后改过控制器、任务提示或检出了另一版本。",
                "在正式使用的控制器上重新运行假数据预检，再执行 --check-only。",
            ),
            (
                "任务怎么停住了？",
                "默认 300 秒无进展、900 秒硬上限；查询会话与账本。",
                "确认中断和 idle 状态，核对已耗请求，按第 25 页恢复。",
            ),
            (
                "新题答对了，为什么改动没留下？",
                "单轮详情是否有旧题回退、跨模块抢答。",
                "比对旧题原先和改后分别由哪个模块回答；缩窄匹配，再在公开题自检。",
            ),
            (
                "为什么生成不了报告？",
                "能否运行 xelatex，环境是否有 ctex、中文字体和绘图库。",
                "先单独重绘图；按构建日志补齐缺项，再编译双语报告。",
            ),
        ],
        [32, 50, 62],
    )
    manual.note(
        "若 L0 提示找不到 reproduce_l0.py，回到完整主分支。标签副本用于 L1，两个源码目录承担不同任务。"
    )
    # Page 29
    manual.page(
        29,
        "",
        "用自己的题做实验时，先验证评分规则，再改六个 AI 助手各自负责的任务。每轮留下的笔记和接下来的计划，都能从仓库找到。",
    )
    manual.heading("在仓库里找到对应证据")
    manual.links(
        ("离线复算脚本", BLOB + "scripts/reproduce_l0.py"),
        ("最终机器人", TREE + "results/bot-final"),
        ("逐轮账本", BLOB + "results/results.tsv"),
    )
    manual.links(
        ("原生 RSI 技能", TREE + "penguin/skills/dialogue-autoresearch-rsi"),
        ("题库制作与盲审", TREE + "benchmark/authoring"),
    )
    manual.paragraph(
        "SKILL.md 说明助手怎样处理任务，MEMORY.md 保存它试过的办法。要看下一步打算做什么，打开 PLAN.md。要查某轮改了什么、有没有留下以及为什么，打开 results.tsv 和该轮记录。"
    )
    manual.heading("把“设备借用”换成自己的业务")
    manual.step(
        "设计能区分上下文的题",
        "例如保持最后一问相同，只改变设备名称、领取地点或押金。为 A、B 各写必需信息与不应出现的信息。",
    )
    manual.step(
        "冻结评测",
        "按题族拆分开发、验证、测试；同源改写留在同一拆分。用探针检查硬编码、答非所问或同时列出互斥答案，确认规则后冻结指纹。",
    )
    manual.step(
        "再检查一次改动该不该留下",
        "先用假数据验证流程，再让助手只看新业务的开发题。验证集选择最终程序，锁定后运行一次独立测试。",
    )
    manual.step(
        "带着实例解释结果",
        "同时报告单题、成对题和旧题回退；附上一组成功的对照和一组失败的对照，让读者看到程序究竟学会了什么。",
    )


def main():
    manual = Manual()
    design(manual)
    preparation(manual)
    desktop_workflow(manual)
    command_line_workflow(manual)
    results_and_resources(manual)
    manual.save(MANUAL / "dist" / "Chatbot-RSI-Lab-Manual.docx")


if __name__ == "__main__":
    main()
