"""Slide text, notes, placements and destinations in presentation order."""

import pymupdf

from layout import (
    ASSETS,
    BORDER,
    INK,
    MANUAL,
    REPOSITORY_URL,
    SECONDARY,
    TINT,
    VIOLET,
    VIOLET_DARK,
    Deck,
    link,
)

REPORT_BLOB = f"{REPOSITORY_URL}/blob/main/report/"
CHINESE_REPORT = REPORT_BLOB + "Chatbot-RSI-v1.0-Report-ZH-CN.pdf"


def design(deck):
    # Slide 01
    deck.page("让 AI 写一个能离线聊天的机器人", "实验设计", cover=True)
    deck.picture(ASSETS / "cover-wave.png", 546, 64, 377, 320)
    deck.text(
        47, 170, 552, 126, "让 AI 写一个\n能离线聊天的机器人", 32, INK, True, line=1.4
    )
    deck.text(
        48,
        313,
        530,
        75,
        "六个 AI 助手分工改代码。每改一次，\n就把整套练习题重做一遍。",
        18,
        VIOLET_DARK,
    )
    deck.rule(48, 463, 864)
    deck.text(48, 484, 295, 22, "Chatbot-RSI", 13, INK, True)
    deck.text(
        320,
        484,
        320,
        22,
        "PenguinHarness  ×  Chatbot-RSI",
        13,
        SECONDARY,
        align="center",
    )
    deck.text(740, 484, 172, 22, "2026 年 12 月", 13, SECONDARY, align="right")
    deck.note(
        "实验从只会固定回复的 B0 开始。大模型在开发期间编写代码，最终机器人可以在断网的 CPU 上运行。",
        ["README.md", "results/run-config.json"],
    )
    # Slide 02
    deck.page(
        "同一句追问，答案为什么会变？",
        "实验设计",
        "两段对话最后都问：“那我去哪儿领它，押金交多少？” 先看各自的前文，再替机器人作答。",
    )
    deck.panel(
        48,
        159,
        418,
        245,
        "第一段对话",
        "“我要借麦克风。”",
        "前面约好，麦克风在 105 室领，押金 120 元。",
        "机器人应答：去 105 室领，押金 120 元。",
    )
    deck.panel(
        486,
        159,
        426,
        245,
        "第二段对话",
        "“我要借三脚架。”",
        "前面约好，三脚架在 203 室领，押金 50 元。",
        "机器人应答：去 203 室领，押金 50 元。",
    )
    deck.strip(
        48,
        427,
        864,
        53,
        "答错就按错题改代码、重跑整套练习题。实验结束后，再用没见过的题检查有没有进步。",
        15.7,
    )
    deck.source("report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf", "查看报告图 1 的离线作答示例", url=CHINESE_REPORT)
    deck.note(
        "这里用简化的前文说明配对题。最后一问一样，正确答案取决于前文。实际发布版在这组借用题的两侧都答对。六个 AI 助手各管一部分代码，系统在整套公开练习题上检验每次修改。",
        ["docs/benchmark-and-metrics.md", CHINESE_REPORT],
    )
    # Slide 03
    deck.page(
        "AI 帮忙写代码，写好的机器人可以离线回答",
        "实验设计",
        "把写好的程序拷到另一台装有 Python 的电脑，即使断网，它也能接着聊天。",
    )
    deck.panel(
        48,
        164,
        418,
        240,
        "写程序时",
        "六个 AI 助手分工",
        "有人负责记住用户说过的条件，有人负责计算或写清单。一个助手改完，就重新做整套练习题。",
    )
    deck.panel(
        486,
        164,
        426,
        240,
        "回答用户时",
        "机器人自己选回复",
        "程序先读前面的聊天，再给几条可能的回复打分，选分数最高的一条。普通电脑的处理器（CPU）就能运行。",
    )
    deck.strip(
        48,
        426,
        864,
        55,
        "这次实验共派了 34 个写代码的任务，留下 32 次修改，开发时一共问了大模型 260 次。",
        15.8,
    )
    deck.source("results/summary.md", "查看这次实验留下的记录")
    deck.note(
        "AI 助手在工作台中称为 Agent。最终机器人只依赖 Python 标准库。它既能选择格式、推理等模块给出的回复，也能从记录对话状态的模块取得答案。",
        ["results/bot-final", "results/summary.md"],
    )
    # Slide 04
    deck.page(
        "为什么要准备三套题？", "实验设计", "写程序、挑版本、给最终版打分，各有一套题。"
    )
    deck.table(
        48,
        158,
        [193, 150, 521],
        [
            ["哪套题", "题数", "什么时候用"],
            ["练习题（开发集）", "240 道", "写代码时用来找错。每改一次，重做这套题。"],
            [
                "选版本的题（验证集）",
                "96 道",
                "停止修改后，让几个版本答题，从中选出最终版。",
            ],
            [
                "最后打分的题（测试集）",
                "另有 96 道",
                "最终版选好后，才打开这套题打分。",
            ],
        ],
        [38, 51, 51, 51],
        15,
    )
    deck.hint(
        48,
        375,
        864,
        98,
        "一组配对题怎样才算通过？",
        "同一个追问配两段不同的前文。麦克风和三脚架都答对，这一组才通过。只对一侧，可以得到那一题的分。",
        16,
    )
    deck.source("docs/benchmark-and-metrics.md", "查看题目数量与判分规则")
    deck.note(
        "每套另有 12 道改写或干扰检查。开发集由 120 道单题与 60 组两段对话组成。验证集和测试集各含 48 道单题及 24 组两段对话。开发阶段另查 21 段对话中的 45 个检查点。",
        [
            "benchmark/corpus-manifest.json",
            "benchmark/public-checkpoints.json",
            "docs/benchmark-and-metrics.md",
        ],
    )


def preparation(deck):
    # Slide 05
    deck.page(
        "你想试用机器人，还是从头写一个？",
        "实验准备",
        "只想看看成品能不能聊，选第一行就够了。",
    )
    deck.table(
        48,
        157,
        [285, 331, 248],
        [
            ["我想做什么", "需要准备什么", "大约要多久"],
            [
                "试用机器人、核对已有分数（L0）",
                "Python 3.10+、完整仓库",
                "直接跑脚本通常数秒，零模型调用",
            ],
            [
                "从头重跑写代码的过程（L1）",
                "Linux、两个账号和已授权的模型",
                "仓库估计约 1 小时；会调用模型",
            ],
            [
                "自己出题再做一次评测（L2）",
                "新题、评分规则和独立审题人员",
                "仓库估计约 2 小时，随题量变化",
            ],
        ],
        [40, 69, 69, 69],
        14,
    )
    deck.strip(
        48,
        427,
        864,
        53,
        "零模型调用指直接运行离线脚本。如果请桌面里的 AI 帮你执行命令，对话本身仍可能调用模型。",
        14.8,
    )
    deck.source("docs/reproduction-guide.md", "查看三种做法与所需环境")
    deck.note(
        "写代码那一轮实际用了 260 次模型请求。重新运行时，耗时、请求数和答对题数都可能变化。",
        ["README.md", "docs/reproduction-guide.md"],
    )
    # Slide 06
    deck.page(
        "最终版在 96 道测试题里答对 34 道",
        "实验准备",
        "24 组多轮题里，只有 5 组的两段对话都答对。先看成绩，再选你想跟着走的步骤。",
    )
    deck.shape(48, 151, 864, 65, TINT)
    deck.navigation(
        64, 170, 830, 32, "先看实验结果：四个版本是怎样一步步进步的？  第 27 页 →", 27
    )
    deck.panel(
        48,
        235,
        418,
        246,
        "路径 A · 第 7–19 页",
        "用桌面工作台",
        "试用成品可直接做第 23 页。完整重跑时先做第 20–24 页，再把终端结果交给桌面助手解释。",
    )
    deck.panel(
        486,
        235,
        426,
        246,
        "路径 B · 第 20–26 页",
        "用命令行",
        "直接复制终端命令，核对已有分数，或让六个 AI 助手从头改代码。",
    )
    deck.navigation(67, 437, 360, 30, "进入桌面步骤 →", 7)
    deck.navigation(505, 437, 360, 30, "进入命令行步骤 →", 20)
    deck.note(
        "34/96 是最终程序在独立测试题上的通过数。5/24 是测试集配对题中两侧均答对的组数，分母和计数口径不同。两种操作方式用的是同一组脚本。",
        ["results/summary.json", "README.md"],
    )


def desktop_workflow(deck):
    # Slide 07
    deck.page(
        "桌面端导览",
        "路径 A · 桌面端",
        "工作台把 AI 助手称为“智能体”（Agent）。在输入框下方选助手和工作区，再发送请求。",
    )
    deck.screenshot("workbench", 435, 147, 477, 321)
    for y, ta, t in [
        (170, 8, "08–11  安装、配置模型和工作区"),
        (228, 12, "12–14  检查能否启动，把打分题单独保管"),
        (286, 15, "15–17  开始改代码，看哪些改动留下了"),
        (344, 18, "18–19  选最终版、打分、生成报告"),
    ]:
        deck.navigation(48, y, 370, 44, t, ta)
    deck.text(
        48,
        431,
        365,
        51,
        "完整重跑共用第 20–24 页的准备步骤。操作人员在终端执行，桌面助手读输出。",
        14,
        SECONDARY,
    )
    deck.note(
        "右图为提供的 PenguinHarness 桌面端主界面截图。图中没有已完成的实验结果。"
    )
    # Slide 08
    deck.page(
        "A1 · 安装并首次打开 PenguinHarness",
        "路径 A · 桌面端",
        "从官网下载对应系统的安装包，启动后按提示连接模型供应商。",
    )
    deck.screenshot("download", 48, 157, 416, 261)
    deck.screenshot("first-launch", 486, 157, 426, 261)
    deck.label_text(
        48,
        431,
        412,
        "1  选择 macOS、Windows 或 Linux",
        "下载页会列出可用架构。",
        13.5,
        27,
    )
    deck.label_text(
        486,
        431,
        426,
        "2  打开模型设置",
        "可在首次启动弹窗中选择供应商，也可稍后配置。",
        13.5,
        27,
    )
    deck.source("", "打开官方下载页", "https://penguin.ooo/download")
    deck.note(
        "左图是官方下载页，右图是首次打开时的供应商对话框。桌面端用于发送开发请求；离线运行最终程序本身只需要 Python。"
    )
    # Slide 09
    deck.page(
        "A2 · 选好聊天用的 AI，再填密钥",
        "路径 A · 桌面端",
        "桌面示例使用 DeepSeek V4.1 Flash。在模型库选好默认模型，再到对应供应商的设置里保存密钥。",
    )
    deck.screenshot("default-model", 48, 157, 418, 233)
    deck.screenshot("provider-settings", 486, 157, 426, 233)
    deck.label_text(
        48, 412, 408, "选择桌面默认模型", "这个模型用于桌面 Agent 对话。", 14, 46
    )
    deck.label_text(
        486,
        412,
        420,
        "配置对应供应商的密钥",
        "从头重跑时，六个助手另用 Penguin Go 授权，见第 22 页。",
        14,
        46,
    )
    deck.source("docs/reproduction-guide.md")
    deck.note(
        "截图展示桌面模型和密钥设置入口。六个 L1 编码助手在 penguin/projects.json 指定 penguin-go/deepseek-flash。开发服务 token 用于连接本机服务，模型授权另在该服务配置。"
    )
    # Slide 10
    deck.page(
        "A3 · 决定在哪台电脑上运行",
        "路径 A · 桌面端",
        "Windows 用户可以用 WSL，在 Windows 上运行 Linux 工具。只想试成品，也可以直接用本机。",
    )
    deck.panel(
        48,
        158,
        418,
        298,
        "只做 L0",
        "使用本机",
        "安装 Python 和 Git，选一个可写目录。克隆仓库后即可运行离线机器人和复算脚本。",
        "不需要配置 SSH、Bubblewrap 或模型评测账号。",
    )
    deck.panel(
        486,
        158,
        426,
        298,
        "完整重跑 L1",
        "使用 Linux / WSL",
        "在本机 WSL 打开工作区，或在「机器管理」添加 Linux 服务器，填写地址、用户名及 SSH 密钥。",
        "远程机器需支持 bwrap，并准备两个不同的非 root 账号。",
    )
    deck.source("docs/reproduction-guide.md")
    deck.note(
        "发起对话的位置、运行控制器的位置和显卡机器无关。该任务使用 CPU。远程执行时，请先验证 SSH 登录及工作目录的读写权限。"
    )
    # Slide 11
    deck.page(
        "A4 · 建立工作区，试跑离线机器人",
        "路径 A · 桌面端",
        "在「智能体」创建 Chatbot RSI，选操作人员的私有工作区。L0 脚本离线运行，通过桌面助手发出请求会调用模型。",
    )
    deck.screenshot("create-agent", 48, 156, 340, 316)
    deck.text(413, 159, 498, 25, "可以发给桌面助手的两条指令", 13, VIOLET, True)
    deck.text(
        413,
        191,
        490,
        92,
        "1. 下载 Prism-Shadow/penguin-harness-chatbot-rsi，运行 scripts/reproduce_l0.py，告诉我核对出的分数。\n"
        "2. 按实验手册第 23 页的四轮示例试聊，贴出机器人的四条回复。",
        15,
    )
    deck.hint(
        413,
        291,
        499,
        182,
        "局限性示例 · 鞋柜对话第四轮",
        "用户\u3000想买个超薄鞋柜，怎么跟房东商量？\n机器人\u3000靠墙立个超薄透气翻斗鞋柜，放活性炭盒散味。\n\n用户问怎么跟房东开口，机器人给的却是选鞋柜的建议。",
        14.1,
    )
    deck.link_text(48, 505, 190, 20, "查看 L0 复算脚本  ↗", link("scripts/reproduce_l0.py"), 10.8)
    deck.link_text(
        250, 505, 215, 20, "打开四轮对话示例  ↗",
        link("README.md") + "#quick-interactive-chat-with-the-evolved-chatbot-l0-pure-python-310-stdlib",
        10.8,
    )
    deck.note(
        "按 README 例子依次把用户发言和机器人原回复写入 history。四轮结束时，最后一句答复重复了第一轮建议。这是本机执行发布版 Final 的输出。左图展示创建 Agent 的表单。\n本机四轮对话原文：\n用户：家里玄关台面老是堆满杂物，看着很烦。\n机器人：靠墙立个超薄透气翻斗鞋柜，放活性炭盒散味。\n用户：主要是两双常穿的鞋和钥匙没地方放。\n机器人：嗯，我听着呢，有事随时跟我说。\n用户：预算两百以内，还不能打孔，怎么布置？\n机器人：这个我先记着了，你再多说点背景，我帮你一起理理。\n用户：想买个超薄鞋柜，怎么跟房东商量？\n机器人：靠墙立个超薄透气翻斗鞋柜，放活性炭盒散味。",
        ["README.md", "results/bot-final"],
    )
    # Slide 12
    deck.page(
        "A5 · 先用几道假题跑一遍，确认流程能走通",
        "路径 A · 桌面端",
        "先完成实验手册第 20–23 页的准备，再在同一个 Bash 终端执行手册第 24 页第 1 步，生成假题检查结果。",
    )
    deck.picture(ASSETS / "preflight.png", 48, 158, 429, 246)
    deck.text(
        48,
        414,
        430,
        63,
        "本次检查输出节选。三组假题从 0 组两段全对，到 1 组，再到 3 组。",
        15,
        SECONDARY,
    )
    deck.hint(
        492,
        158,
        420,
        148,
        "把检查结果贴给桌面助手",
        "“工具就绪了吗？B0、B1 和最终版各通过几组假题？改错旧题或再次开测时发生了什么？”",
        15.5,
    )
    deck.label_text(
        492,
        331,
        420,
        "怎样理解 ready 为 true？",
        "工具和题库已通过检查。六个助手的模型授权与两个账号的目录权限，在第 13–14 页继续核对。",
        15,
        95,
    )
    deck.source("controller/preflight_chain.py", "查看生成这些结果的脚本")
    deck.note(
        "图为本次执行 setup_repro_env.py 与 preflight_chain.py 所生成 JSON 的选取字段，展示工具原始字段与值。这里的三组是假题，仅用于验证流程。",
        ["controller/preflight_chain.py", "docs/reproduction-guide.md"],
    )
    # Slide 13
    deck.page(
        "A6 · 把写代码和打分放在两个账号里",
        "路径 A · 桌面端",
        "改代码时只能看练习题。另外两套题和它们的附加检查由打分账号保管，共四个文件。",
    )
    deck.table(
        48,
        157,
        [132, 256, 476],
        [
            ["执行方", "工作位置", "操作"],
            [
                "评测账号",
                "主目录内的封存目录（0700）",
                "保存 validation.json、test.json 和各自的 -robustness.json，按起始版本的清单核验指纹。",
            ],
            [
                "开发账号",
                "独立克隆的起始源码",
                "给六个 AI 助手分工，逐个核对它用的模型、授权和工作目录。",
            ],
        ],
        [37, 75, 74],
        14.3,
    )
    deck.hint(
        48,
        365,
        864,
        110,
        "操作人员在终端分工并核对",
        "按配套手册第 24 页注册六个助手，核对模型授权和工作目录。把不含密钥或评测题的检查摘要交给桌面助手解释。",
        15.5,
    )
    deck.source("docs/controller-operations.md", "查看双账号与封存评测配置")
    deck.note(
        '操作员另备可信控制器，与开发账号的源码都使用同一标签的干净检出。将发布版与题目答案放在开发账号不可读的位置。四份文件是 validation.json、validation-robustness.json、test.json、test-robustness.json。用评测账号在可信源码上运行 python3 -B benchmark/verify_corpus.py --sealed-directory "$SEALED"。注册 development 会处理七个角色，其中六个是编码助手，另一个是 public_quality。',
        [
            "penguin/projects.json",
            "benchmark/verify_corpus.py",
            "docs/controller-operations.md",
        ],
    )
    # Slide 14
    deck.page(
        "A7 · 检查程序能不能启动",
        "路径 A · 桌面端",
        "在准备账号和目录的同一个 Bash 终端，运行第 24 页的 launch_lab --check-only。",
    )
    deck.steps(
        48,
        166,
        408,
        [
            "填写开发与评测账号，以及两侧运行目录。",
            "指定同一源码标签、开发服务 token 文件、预检凭据和封存目录。",
            "核对同时做几个任务、做几轮，以及最多能问 AI 几次。",
        ],
        74,
        16,
    )
    deck.code(
        483,
        164,
        429,
        175,
        "本机双账号启动检查 · 输出节选",
        [
            '"started": false',
            '"sealed_permissions_and_hashes_checked": 4',
            '"parallel": 4',
            '"passes": 4',
        ],
        13.4,
        27,
    )
    deck.hint(
        483,
        362,
        429,
        112,
        "这几行是什么意思？",
        "程序还没启动，四份评测文件都检查通过了。只练习开发流程时可用 --development-only，此时计数为 0。",
        15,
    )
    deck.source("controller/launch_wsl.py", "查看启动检查及返回字段")
    deck.note(
        "本机在断网容器中以两个独立非 root 账号验证了 rsi-swarm-v1 的启动检查，四份封存文件的权限和哈希均通过。该命令检查启动条件，未发起模型任务。完整参数见第 24 页。",
        ["controller/launch_wsl.py", "docs/controller-operations.md"],
    )
    # Slide 15
    deck.page(
        "A8 · 从一题都答不对的版本开始改（B0）",
        "路径 A · 桌面端",
        "第一次有了答对题目的版本，就记为 B1。此后每交来一次修改，整个程序都要重做练习题。",
    )
    deck.hint(
        48,
        157,
        864,
        96,
        "操作人员在刚做完检查的终端启动",
        "确认检查通过和本次预算后，执行 launch_lab --start-real。保留这个终端，另开终端按第 25 页看进度。",
        16,
    )
    deck.table(
        48,
        279,
        [168, 304, 392],
        [
            ["阶段", "控制器的动作", "本次发布记录"],
            ["B0 → B1", "最多 2 个任务、16 次模型请求", "B1 首次答对 1/240 道开发题"],
            [
                "后续迭代",
                "最多 4 个并行任务，每任务最多 8 次请求",
                "含 B1 在内，全程 34 个任务，保留 32 次修改",
            ],
            [
                "停止",
                "按剩余预算和调度条件结束",
                "发布那一轮预算 264 次，实际用了 260 次",
            ],
        ],
        [34, 45, 45, 48],
        13.4,
    )
    deck.source("results/run-config.json", "查看本次运行配置")
    deck.note(
        "示例预算 256 次已经包含 B1 引导阶段。归档运行的 run-config.json 和 dispatch.json 记录上限 264、实际 260。四轮调度和 34 个任务是不同计数，重新运行的停点会变化。",
        ["results/run-config.json", "results/dispatch.json", "results/b1-lock.json"],
    )
    # Slide 16
    deck.page(
        "A9 · 看每轮改了什么，有没有保留",
        "路径 A · 桌面端",
        "从 PLAN.md 看下一步打算改什么，从 results.tsv 看这一轮改了什么、有没有留下。",
    )
    deck.shape(48, 171, 529, 292, "FCFBFE", BORDER)
    deck.development_chart(59, 193, 510, 247)
    deck.label_text(
        602,
        171,
        310,
        "运行中",
        "操作人员按第 25 页以开发账号运行 observe，再把进度摘要贴给桌面助手解释。",
        15,
        89,
    )
    deck.label_text(
        602,
        304,
        310,
        "运行结束后",
        "用 report_run.py 汇总。折线取自发布记录：第 22 轮为 80/240，Final 为 130/240。",
        15,
        95,
    )
    deck.text(
        48,
        473,
        864,
        25,
        "按 results.tsv 的保留顺序计算，开发题净增：接话 36、格式 26、追问 23、推理 22、状态 14、常识 9。",
        13.5,
        VIOLET_DARK,
        True,
    )
    deck.source("report/trajectory_full.json", "查看曲线的原始数据")
    deck.note(
        "曲线按 35 个归档快照排列，涵盖 B0 及 34 个编码任务。横轴沿用账本的轮号，编号并非连续；被拒绝的候选不会提高保留版本曲线。按 results.tsv 的保留顺序，把当前保留版比上一保留版多答对的题记给当轮助手，共 130 道，与报告图 7b 一致。",
        ["results/PLAN.md", "results/results.tsv", "report/trajectory_full.json"],
    )
    # Slide 17
    deck.page(
        "A10 · 多答对 5 道，为什么这次改动还是被撤回了？",
        "路径 A · 桌面端",
        "它让一道原本答对的题答错了。用户问“最后七天怎么排复习”，机器人却开始解释一个星期有七天。",
    )
    deck.panel(
        48,
        164,
        418,
        293,
        "R06 · 退回",
        "新增 5 道，答错 1 道旧题",
        "新增的正确答案来自常识题。复习计划题却从对变错，于是程序撤回整次修改。",
        "这条规则要求：原本答对的练习题必须保住。",
    )
    deck.panel(
        486,
        164,
        426,
        293,
        "R09 · 保留",
        "把适用条件写得更具体",
        "第 9 轮只在更明确的条件下给常识答案。又多答对 5 道，原来答对的题也都保住了。",
        "该轮客观单轮题从 4/75 提至 9/75。",
    )
    deck.source("results/reports/rounds/round-06.md", "查看第 6 轮原始记录")
    deck.note(
        "第 6 轮的报告记载一条旧题回退、一次路由抢答。第 9 轮是后续独立一轮，其起点已经包含其他助手的新修改。",
        ["results/reports/rounds/round-06.md", "results/reports/rounds/round-09.md"],
    )
    # Slide 18
    deck.page(
        "A11 · 选好最终版，再打开测试题打分",
        "路径 A · 桌面端",
        "评测账号用验证题选出最终版（Final），保存版本编号，再打开测试题打一次分。",
    )
    deck.hint(
        48,
        155,
        864,
        91,
        "操作人员先读结果，再请桌面助手解释",
        "按第 26 页读取两边的文件，核对运行编号。把最终版的答对题数和给分要点贴给助手，评测题由打分账号保管。",
        15.8,
    )
    deck.table(
        48,
        274,
        [210, 237, 197, 220],
        [
            ["发布版 Final", "答对题数", "答到的给分要点", "两段对话都答对的组数"],
            ["验证集 · 用于选版本", "31 / 96", "65 / 149", "4 / 24"],
            ["测试集 · 锁定后评测", "34 / 96", "70 / 146", "5 / 24"],
        ],
        [38, 52, 52],
        15.5,
    )
    deck.text(
        48,
        445,
        860,
        37,
        "一组里的两段对话都答对，才计入最后一列。写代码时，六个助手只能知道练习题的结果。",
        15,
        SECONDARY,
    )
    deck.source("results/summary.json", "查看最终锁定记录及封存评测结果")
    deck.note(
        "启动器在完整模式下自动把开发端 handoff.json 交给评测端，写为 candidate-handoff.json，再由评测端选模和打开测试题。此步骤读取首次结果。固定测试集后来已随发布版公开。对相同数据重新计分属于复算；要做全新的盲测，需要另备从未向编码端披露的材料。",
        ["results/summary.json", "docs/experiment-design.md"],
    )
    # Slide 19
    deck.page(
        "A12 · 重建发布版报告，或汇总本次成绩",
        "路径 A · 桌面端",
        "从第 22 轮到最终版，练习题从 80/240 增到 130/240，测试题从 24/96 增到 34/96。",
    )
    deck.report_figure(
        "report/figures/fig4_fitting_regime_zh.pdf",
        48,
        160,
        553,
        310,
        pymupdf.Rect(0, 0, 605, 296.33),
    )
    deck.hint(
        627,
        155,
        285,
        155,
        "先选这次要讲的结果",
        "看发布版时，用归档数据重建报告。看新运行时，用本次锁定版本和评分摘要解释结果。",
        15.3,
    )
    deck.label_text(
        627,
        328,
        285,
        "14 类题的表现",
        "4 类在新题上较稳定，6 类对措辞敏感，4 类始终较弱。开发与测试通过率之差从 8.3 扩大到 18.8 个百分点。",
        14.5,
        122,
    )
    deck.source("report/Chatbot-RSI-v1.0-Report-ZH-CN.pdf", "打开中文版实验报告", url=CHINESE_REPORT)
    deck.note(
        "左图取自中文技术报告图 5 的 a、b 两部分。报告对 14 类题作描述性分类：4 类表现较稳定，6 类对表面措辞敏感，4 类开发与测试都较弱。该诊断来自这次轨迹，不能据此证明接受门禁必然防止测试误差反弹。",
        [f"{REPOSITORY_URL}/tree/main/report/figures", CHINESE_REPORT],
    )


def command_line_workflow(deck):
    # Slide 20
    deck.page(
        "用命令行做实验",
        "路径 B · 命令行",
        "只试用成品可直接做第 23 页。完整重跑先在 Linux 创建开发、评测两个普通账号，再配置服务和源码。",
    )
    for yy, sec, tag, body, pageid in [
        (
            166,
            "21–22",
            "安装工具",
            "新装 Ubuntu / Debian 时，按手册第 20 页创建账号并检查两个 UID。",
            21,
        ),
        (
            262,
            "23–24",
            "核对已有分数",
            "下载发布成果，核对预检凭据与独立评测设置。",
            23,
        ),
        (358, "25–26", "从头重跑", "看助手改了什么，选出最终版，再打开打分结果。", 25),
    ]:
        deck.rule(48, yy, 864)
        deck.text(49, yy + 19, 102, 34, sec, 21, VIOLET, True)
        deck.navigation(168, yy + 18, 340, 35, tag + " →", pageid)
        deck.text(520, yy + 20, 390, 46, body, 15, SECONDARY)
    deck.source("docs/controller-operations.md")
    deck.note(
        "只试成品可直接到第 23 页。从头重跑时，在操作人员 Bash 终端创建账号并确认看到 Account checks passed，然后在同一终端准备后续变量。以下为 Ubuntu / Debian 示例。\n\n"
        + (MANUAL / "examples/accounts.sh").read_text(encoding="utf-8").rstrip()
    )
    # Slide 21
    deck.command_slide(
        "B1 · 安装工具，检查程序能在隔离环境里运行",
        "这里用沙箱把写代码的程序限制在指定目录。在目标 Linux 机器上，用开发账号安装工具并检查。",
        [
            "$ curl -fsSL https://penguin.ooo/install.sh | sh",
            "$ penguin -v",
            "$ command -v python3 git bwrap runuser",
            "",
            "$ bwrap --unshare-all --ro-bind /usr /usr \\",
            "    --ro-bind-try /lib /lib \\",
            "    --ro-bind-try /lib64 /lib64 /usr/bin/true",
        ],
        [
            "切换到开发账号（示例：sudo -iu rsiopt），安装 CLI。",
            "先确认两个 UID 均大于 0，且彼此不同。完整账号命令见第 20 页备注。",
        ],
        "bwrap 命令应成功退出。检查 Python 版本至少为 3.10。",
        "docs/reproduction-guide.md",
        size=13.1,
    )
    deck.note(
        "从官网下载。重跑前用 penguin -v 记录实际安装的版本，并按第 22–24 页核对模型授权、沙箱和启动条件。若 runuser 已安装但不在 PATH，检查系统 sbin 路径。",
        ["docs/reproduction-guide.md"],
    )
    # Slide 22
    deck.page(
        "B2 · 用一个账号写代码，另一个账号单独打分",
        "路径 B · 命令行",
        "写代码的账号需要连接 AI。打分的账号保管另外两套题，在本地运行评分程序。",
    )
    deck.code(
        48,
        156,
        421,
        179,
        "开发账号 · 端口 49736",
        ["$ penguin server --host 127.0.0.1 \\", "    --port 49736"],
        13.7,
        24,
    )
    deck.code(
        490,
        156,
        422,
        179,
        "可选评审服务 · 评测账号 · 端口 49737",
        ["$ penguin server --host 127.0.0.1 \\", "    --port 49737"],
        13.7,
        24,
    )
    deck.label_text(
        48,
        359,
        418,
        "开发服务",
        "六个写代码的助手使用 penguin-go/deepseek-flash。在开发服务开通 Penguin Go，DEV_TOKEN 填本机服务的 token 文件路径。",
        14.5,
        103,
    )
    deck.label_text(
        490,
        359,
        422,
        "评测隔离",
        "在开发端启用 penguin-bwrap，屏蔽评测主目录及共享挂载。49737 供另行配置的评审角色使用。",
        14.5,
        103,
    )
    deck.source("docs/penguin-setup-and-handoff.md", "查看服务和项目设置")
    deck.note(
        "记录中的开发服务为 localhost:49736，另行配置的评审服务为 localhost:49737。CLI 自动封存判分走独立 Unix 账号，不需要 49737 服务。生成回复的标准库机器人不会调用这些服务。开发端禁读评测 home；完整设置还需检查挂载路径。",
        ["docs/penguin-setup-and-handoff.md", "docs/reproduction-guide.md"],
    )
    # Slide 23
    deck.page(
        "B3 · 下载发布版，复算三个版本",
        "路径 B · 命令行",
        "在操作人员的私有目录运行（L0）。复算看分数是否一致；第 11 页的鞋柜对话能看出程序仍会答偏。",
    )
    deck.code(
        48,
        156,
        551,
        313,
        "L0 · 在新目录中执行",
        [
            "org=https://github.com/Prism-Shadow",
            'git clone "$org/penguin-harness-chatbot-rsi.git"',
            "cd penguin-harness-chatbot-rsi",
            "git checkout --detach c8338cb0e",
            "python3 -B scripts/reproduce_l0.py",
            "",
            "# 可选：重绘报告图表",
            "python3 -B report/make_figures.py",
        ],
        12.7,
        26,
    )
    deck.hint(
        621,
        156,
        291,
        164,
        "运行后应该看到什么",
        "开发集\u3000130 / 240\n验证集\u300031 / 96\n测试集\u300034 / 96",
        16.2,
    )
    deck.label_text(
        621,
        343,
        291,
        "从头重跑要另建目录",
        "从 rsi-swarm-v1 分别克隆可信控制器和开发源码。两份须是同一提交。发布账本记录的起点为 b57d2637。",
        14.7,
        105,
    )
    deck.source("scripts/reproduce_l0.py", "打开 L0 脚本")
    deck.note(
        "L0 输出逐一给出 B0、B1、Final 的三套分数。L1 启动器检查两份起始源码处于同一提交并且工作树干净。标签 rsi-swarm-v1 含起始控制器，不含 scripts/reproduce_l0.py。绘图另需 matplotlib、numpy 以及中文字库。",
        ["scripts/reproduce_l0.py", "docs/reproduction-guide.md"],
    )
    # Slide 24
    deck.page(
        "B4 · 给助手分工，检查开始前的设置",
        "路径 B · 命令行",
        "本例预算 256 次，包含 B1 引导。发布那轮上限 264 次、实际使用 260 次。先完成配套手册第 20–24 页的准备。",
    )
    deck.code(
        48,
        154,
        554,
        332,
        "操作人员 Bash · 在此终端定义并检查",
        (MANUAL / "examples/launch_lab.sh").read_text(encoding="utf-8").splitlines(),
        11.9,
        21.2,
    )
    deck.text(623, 156, 285, 23, "运行前先准备", 14, VIOLET, True)
    deck.text(
        623,
        188,
        285,
        157,
        "按手册第 24 页准备两份起始代码，保存假题检查结果，注册助手。\n\n沿用同一终端的账号、目录、令牌文件路径和运行编号。",
        13.7,
    )
    deck.hint(
        620,
        353,
        292,
        133,
        "核对输出",
        "假题的 ready 只说明工具和题库通过。正式启动检查应返回 started: false，且四份封存文件通过校验。",
        13.6,
    )
    deck.link_text(
        48,
        505,
        360,
        20,
        "克隆源码与注册开发项目  ↗",
        link("docs/reproduction-guide.md") + "#2-check-before-starting",
        10.8,
    )
    deck.link_text(
        480,
        505,
        410,
        20,
        "双账号封存评测的完整启动命令  ↗",
        link("docs/controller-operations.md") + "#launch-with-sealed-evaluation",
        10.8,
    )
    deck.note(
        '在设置完手册第 20–23 页的账号、目录与模型服务后，在同一操作人员 Bash 终端依次执行以下两段命令，再执行本页的启动检查。\n\nREPO=https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi.git\nsudo git clone --depth 1 -b "$RSI_TAG" --single-branch \\\n  "$REPO" "$CONTROL_SOURCE"\nsudo runuser -u "$OPT_USER" -- git clone --depth 1 \\\n  -b "$RSI_TAG" --single-branch "$REPO" "$OPT_SOURCE"\ncd "$CONTROL_SOURCE"\nexport PATH="$PATH:/usr/sbin"\npython3 -B controller/setup_repro_env.py\npython3 -B controller/preflight_chain.py --out "$PREFLIGHT"\n\nfor f in validation validation-robustness test test-robustness; do\n  sudo install -m 0600 -o "$EVAL_USER" \\\n    "$DATA_SOURCE/benchmark/$f.json" "$SEALED/$f.json"\ndone\nsudo runuser -u "$OPT_USER" -- python3 -B \\\n  "$OPT_SOURCE/penguin/configure.py" development \\\n  --server http://127.0.0.1:49736 --token-file "$DEV_TOKEN" \\\n  --workspace "$OPT_SOURCE" --apply',
        ["docs/controller-operations.md", "penguin/configure.py"],
    )
    # Slide 25
    deck.page(
        "B5 · 开始改代码，查看运行进度",
        "路径 B · 命令行",
        "第 24 页检查通过后，在原终端启动并保持窗口开启。另开操作人员终端，填入同一组运行变量后查看进度。",
    )
    deck.code(
        48,
        155,
        557,
        307,
        "操作人员的两个终端 · 使用同一运行编号",
        [
            "# 终端 1：开始真实模型调用",
            "launch_lab --start-real",
            "",
            "# 终端 2：填入同一组变量后，以开发账号查看",
            'cd "$CONTROL_SOURCE"',
            'sudo runuser -u "$OPT_USER" -- python3 -B \\',
            "  controller/main.py observe \\",
            '  --run-dir "$OPT_RUNS/$RUN_ID"',
            'sudo runuser -u "$OPT_USER" -- python3 -B \\',
            "  controller/report_run.py \\",
            '  --run-dir "$OPT_RUNS/$RUN_ID"',
        ],
        12.5,
        23,
    )
    deck.label_text(
        629,
        162,
        281,
        "观察什么",
        "看每轮改了什么、改动有没有留下、还能问 AI 几次。observe 只读取当前状态。",
        15.3,
        92,
    )
    deck.hint(
        628,
        306,
        284,
        156,
        "中断后",
        "先核对会话、已用请求和账本，再按仓库恢复流程在同一运行 ID 上加 --resume。",
        15.2,
    )
    deck.source("docs/controller-operations.md", "观察与恢复指令")
    deck.note(
        "控制器在同一批次并行生成候选，集成和复测依次进行。比较串行与并发或有无自检，可用 controller/compare_dispatch.py 的 parallel / self-check 模式，两次比较应有独立预算。",
        ["docs/controller-operations.md", "controller/compare_dispatch.py"],
    )
    # Slide 26
    deck.page(
        "B6 · 确认最后测的是哪个版本，再打开成绩文件",
        "路径 B · 命令行",
        "操作人员先核对两侧的运行编号，再分别以开发账号和评测账号读取交接与成绩文件。",
    )
    deck.panel(
        48,
        156,
        418,
        281,
        "新运行的评测目录",
        "核对锁定版本",
        "开发账号读取 handoff.json。评测账号核对 final-lock.json 的获选版本，再读 test-summary.json。只分享得分摘要。",
    )
    deck.code(
        486,
        156,
        426,
        173,
        "发布版 · 在主分支（main）的代码目录中",
        [
            "$ python3 -B scripts/reproduce_l0.py",
            "$ python3 -B report/build_reports.py",
        ],
        13.1,
        28,
    )
    deck.text(
        487,
        350,
        423,
        86,
        "脚本调用 make_figures.py 重绘图表，再用 XeLaTeX 编译中英文各 5 页的实验报告。",
        16,
    )
    deck.strip(
        48,
        449,
        864,
        39,
        "重新跑出的成绩属于新的运行目录。要用它们出报告，先替换报告使用的轨迹数据和正文数值。",
        13.1,
    )
    deck.source("report/build_reports.py", "查看报告构建脚本", url=REPORT_BLOB + "build_reports.py")
    deck.note(
        "按实验手册第 23 页将主分支（main）下载到单独目录，再运行本页命令。报告脚本使用仓库里的逐轮得分和中英文 TeX 源稿。撰写新运行的报告时，另用该次运行保存的数据。",
        [
            REPORT_BLOB + "build_reports.py",
            REPORT_BLOB + "make_figures.py",
            "controller/launch_wsl.py",
        ],
    )


def results_and_resources(deck):
    # Slide 27
    deck.page(
        "最终版在 96 道测试题里答对 34 道",
        "结果与资源",
        "四个版本回答相同的 96 道测试题。Final 通过 34 道，比中间版本 R22 多 10 道。",
    )
    deck.table(
        48,
        153,
        [157, 209, 209, 289],
        [
            ["程序版本", "开发集 · 240 道", "验证集 · 96 道", "测试集 · 96 道"],
            [
                "B0\u3000起点",
                "0 / 240\u30000.0%",
                "0 / 96\u30000.0%",
                "0 / 96\u30000.0%",
            ],
            [
                "B1\u3000首次得分",
                "1 / 240\u30000.4%",
                "1 / 96\u30001.0%",
                "1 / 96\u30001.0%",
            ],
            [
                "R22\u3000中间版本",
                "80 / 240\u300033.3%",
                "25 / 96\u300026.0%",
                "24 / 96\u300025.0%",
            ],
            [
                "Final\u3000锁定版本",
                "130 / 240\u300054.2%",
                "31 / 96\u300032.3%",
                "34 / 96\u300035.4%",
            ],
        ],
        [35, 40, 40, 40, 43],
        14.8,
    )
    deck.hint(
        48,
        374,
        864,
        106,
        "怎样读这张表？",
        "最终版用验证题选定，选完才打开测试题。表里的四版本对比是在实验结束后补测的。最终版答到了 70/146 个测试给分要点，24 组配对题有 5 组两段都答对。",
        15.7,
    )
    deck.source("report/trajectory_full.json", "查看各快照的开发、验证与测试轨迹")
    deck.note(
        "R22 数据取自 35 个快照的事后回放。B0、B1、Final 的三套通过数另经本机 L0 复算。Final 还通过了 21 段开发对话的全部 45 个检查点。按 results.tsv 的保留顺序归集相邻版本的通过题数差值，接话、格式、追问、推理、状态和常识助手分别净增 36、26、23、22、14、9 道开发题。共派发 34 个编码任务，形成 33 个有效候选，32 个被接受。",
        ["results/summary.json", "report/trajectory_full.json", "results/summary.md"],
    )
    # Slide 28
    deck.page(
        "常见问题排查",
        "结果与资源",
        "先看出错的是离线复算、预检、模型任务，还是报告编译。",
    )
    deck.table(
        48,
        156,
        [222, 642],
        [
            ["现象", "检查与处理"],
            [
                "为什么找不到复算脚本？",
                "回到含 results/milestones/ 的发布提交。起始标签用于 L1。",
            ],
            [
                "为什么隔离环境启动不了？",
                "用普通用户检验用户命名空间，确认 runuser 已安装并在 PATH 中。",
            ],
            [
                "为什么启动检查没通过？",
                "检查双账号、目录属主、封存文件权限和哈希。改过控制器后重新生成预检凭据。",
            ],
            [
                "任务怎么停住了？",
                "检查 dispatch.json 和服务会话。核对 300 秒无进展、900 秒硬上限，再按记录恢复。",
            ],
            [
                "新题答对了，为什么改动没留下？",
                "查看 round-NN.json 的 regressed 和 intercepted，定位哪道旧题被哪个模块接走。",
            ],
            [
                "为什么生成不了报告？",
                "安装 matplotlib、numpy、XeLaTeX、ctex 与所需字体，再运行报告脚本。",
            ],
        ],
        [33, 42, 44, 47, 47, 47, 44],
        13.2,
    )
    deck.source("docs/controller-operations.md", "查看故障排查与恢复")
    deck.note(
        "预检凭据与控制器指纹绑定。不要用新的运行 ID 覆盖旧账本或重开测试集合。模型请求预算耗尽与运行时间到期是两件事。",
        [
            "docs/controller-operations.md",
            "controller/launch_wsl.py",
            "report/build_reports.py",
        ],
    )
    # Slide 29
    deck.page(
        "实验代码、数据与工具",
        "结果与资源",
        "换成自己的业务题时，先写出同一追问在两种条件下各应怎样答，再分别划分开发、验证和测试场景。",
    )
    for y, head, lab, href in [
        (
            161,
            "Chatbot-RSI 实验仓库",
            "使用说明、对话提示词与复算步骤",
            link("README.md"),
        ),
        (236, "最终机器人与运行账本", "标准库程序、逐轮修改和得分", link("results")),
        (
            311,
            "PenguinHarness",
            "下载桌面端与命令行工具",
            "https://penguin.ooo/download",
        ),
        (
            386,
            "中文实验报告",
            "5 页报告、原始图表和逐轮分析",
            CHINESE_REPORT,
        ),
    ]:
        deck.rule(48, y, 475)
        deck.text(48, y + 8, 475, 24, head, 16, INK, True)
        deck.link_text(48, y + 35, 475, 25, lab + "  ↗", href, 13.5)
    deck.shape(561, 161, 351, 300, TINT)
    deck.text(581, 179, 314, 32, "自定义实验入口", 18, VIOLET_DARK, True)
    for j, (h, t, p) in enumerate(
        [
            ("改题目和判分规则", "benchmark/authoring/", "benchmark/authoring"),
            (
                "改六个 AI 助手各自负责的任务",
                "penguin/projects.json",
                "penguin/projects.json",
            ),
            ("看每轮留下的笔记和接下来的计划", "agent-memory/ 与 PLAN.md", "results"),
        ]
    ):
        deck.text(581, 236 + j * 73, 312, 22, h, 14, INK, True)
        deck.link_text(581, 262 + j * 73, 317, 24, t + "  ↗", link(p), 12.8)
    deck.source("docs/roles-and-concurrency.md", "查看六个助手怎样分工")
    deck.note(
        "助手的 RSI 技能由 penguin/skills/dialogue-autoresearch-rsi/SKILL.md 定义；results/agent-memory 记录各个助手跨轮状态。增加新业务题时，同一场景的变体应留在同一数据划分里。",
        [
            "benchmark/authoring",
            "penguin/projects.json",
            "penguin/skills/dialogue-autoresearch-rsi/SKILL.md",
            "results/PLAN.md",
        ],
    )


def main():
    deck = Deck()
    design(deck)
    preparation(deck)
    desktop_workflow(deck)
    command_line_workflow(deck)
    results_and_resources(deck)
    deck.save(MANUAL / "dist")


if __name__ == "__main__":
    main()
