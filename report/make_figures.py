import csv
import json
import math
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib import font_manager
from matplotlib.colors import to_hex, to_rgba
import numpy as np

# Editable vector text in both PDF and SVG
plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["ps.fonttype"] = 42
plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["axes.unicode_minus"] = False

BASE_DIR = Path(__file__).resolve().parent
FIG_DIR = BASE_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

TRAJ = json.loads((BASE_DIR / "trajectory_full.json").read_text(encoding="utf-8"))
LEDGER = BASE_DIR.parent / "results" / "results.tsv"


def lane_gains_from_ledger(path: Path = LEDGER):
    """Recompute per-lane net gain round by round from the committed ledger.

    Each kept round credits (candidate passed - previous kept passed) to the
    lane that ran it; reverted, crashed and unsubmitted rounds credit nothing.
    """
    rows = sorted(csv.DictReader(path.open(encoding="utf-8"), delimiter="\t"),
                  key=lambda row: int(row["round"]))
    gains, kept, dispatched = {}, {}, {}
    retained = 0
    for row in rows:
        lane = row["lane"]
        if lane == "baseline":
            continue
        dispatched[lane] = dispatched.get(lane, 0) + 1
        if row["status"] != "keep":
            continue
        passed = int(row["total_passed"])
        if passed < retained:
            raise ValueError(f"round {row['round']} drops below the retained score")
        gains[lane] = gains.get(lane, 0) + (passed - retained)
        kept[lane] = kept.get(lane, 0) + 1
        retained = passed
    if sum(gains.values()) != retained:
        raise ValueError("lane gains do not add up to the retained total")
    return gains, kept, dispatched, retained


# ---------------------------------------------------------------------------
# 1. W3C WCAG 2.1 Contrast & OKLCH 6:3:1 Hierarchical Color System
# ---------------------------------------------------------------------------
def oklch_to_hex(L: float, C: float, h_deg: float) -> str:
    h_rad = math.radians(h_deg)
    a = C * math.cos(h_rad)
    b = C * math.sin(h_rad)

    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3

    r_lin = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g_lin = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b_lin = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    def to_srgb(x: float) -> int:
        x = max(0.0, min(1.0, x))
        val = 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1.0 / 2.4)) - 0.055
        return int(round(max(0.0, min(1.0, val)) * 255))

    return f"#{to_srgb(r_lin):02X}{to_srgb(g_lin):02X}{to_srgb(b_lin):02X}"


def rel_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def w3c_contrast(hex1: str, hex2: str) -> float:
    l1, l2 = rel_luminance(hex1), rel_luminance(hex2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


# 60:30:10 is a visual hierarchy: paper and quiet surfaces, slate structures,
# then a small teal accent. Warm ink is reserved for explicit failure markers.
BG_PAPER    = "#FFFFFF"
BG_PANEL    = oklch_to_hex(0.977, 0.003, 250)
RULE_GRID   = oklch_to_hex(0.925, 0.005, 250)
RULE_BORDER = oklch_to_hex(0.805, 0.013, 250)  # Decorative hairlines
INK_DARK    = oklch_to_hex(0.255, 0.013, 250)
INK_MID     = oklch_to_hex(0.425, 0.014, 250)
INK_MUTED   = oklch_to_hex(0.520, 0.018, 250)

SLATE_1     = oklch_to_hex(0.395, 0.041, 250)
SLATE_2     = oklch_to_hex(0.535, 0.039, 250)
SLATE_3     = oklch_to_hex(0.633, 0.025, 250)
DATA_BLUE   = oklch_to_hex(0.510, 0.075, 248)
ACCENT_TEAL = oklch_to_hex(0.461, 0.061, 181)
SIGNAL_RED  = oklch_to_hex(0.465, 0.075, 27)
GAP_INK     = oklch_to_hex(0.460, 0.106, 53)
GAP_WASH    = oklch_to_hex(0.960, 0.018, 45)

# Match the warm, translucent accents used in the motivation figure.
CARD_BORDER = to_rgba(SLATE_1, 0.20)
CARD_INPUT  = to_rgba(DATA_BLUE, 0.10)
CARD_SAGE   = to_rgba("#a8c5b8", 0.32)
CARD_SAND   = to_rgba("#e8d4b8", 0.23)
CARD_PAPER  = "#faf9f7"


def verify_palette_w3c():
    # WCAG 2.2 contrast targets for normal text and meaningful graphics.
    text_pairs = [
        (ink, surface)
        for ink in (INK_DARK, INK_MID, INK_MUTED, SLATE_1, SLATE_2, ACCENT_TEAL, SIGNAL_RED)
        for surface in (BG_PAPER, BG_PANEL)
    ]
    card_surfaces = [
        to_hex([1 - opacity * (1 - channel) for channel in rgb])
        for *rgb, opacity in (CARD_INPUT, CARD_SAGE, CARD_SAND)
    ]
    text_pairs += [(INK_DARK, surface) for surface in card_surfaces]
    text_pairs += [(BG_PAPER, DATA_BLUE), (ACCENT_TEAL, card_surfaces[1]), (GAP_INK, GAP_WASH)]
    graphics_pairs = [(SLATE_3, BG_PAPER), (SLATE_3, BG_PANEL),
                      (ACCENT_TEAL, card_surfaces[1]), (DATA_BLUE, BG_PANEL)]
    for pairs, minimum in ((text_pairs, 4.5), (graphics_pairs, 3.0)):
        for fg, bg in pairs:
            ratio = w3c_contrast(fg, bg)
            assert ratio >= minimum, f"Contrast {fg} / {bg}: {ratio:.2f} < {minimum}"


def set_font(zh: bool):
    heading, prose, labels = report_fonts(zh)
    plt.rcParams["font.family"] = labels
    return heading, prose


def draw_card(ax, x, y, width, height, face=BG_PAPER, *, edge=CARD_BORDER, radius=0.11, zorder=2):
    card = mpatches.FancyBboxPatch(
        (x, y), width, height, boxstyle=f"round,pad=0.014,rounding_size={radius}",
        facecolor=face, edgecolor=edge, linewidth=0.7, zorder=zorder,
    )
    ax.add_patch(card)
    return card


def clean_axes(ax, grid_axis: str = "y"):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(RULE_BORDER)
    ax.spines["bottom"].set_color(RULE_BORDER)
    ax.spines["left"].set_linewidth(0.75)
    ax.spines["bottom"].set_linewidth(0.75)
    ax.tick_params(axis="both", colors=INK_MID, labelsize=8.0, length=3.0, width=0.75)
    if grid_axis in ("x", "y", "both"):
        ax.grid(True, axis=grid_axis, color=RULE_GRID, lw=0.55, ls="-", zorder=0)
    ax.set_axisbelow(True)


def save_both(fig, stem: str, zh: bool):
    suffix = "_zh" if zh else ""
    fig.savefig(FIG_DIR / f"{stem}{suffix}.pdf", bbox_inches="tight", pad_inches=0.06)
    svg = FIG_DIR / f"{stem}{suffix}.svg"
    fig.savefig(svg, bbox_inches="tight", pad_inches=0.06)
    lines = svg.read_text(encoding="utf-8").splitlines()
    svg.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8", newline="\n")
    plt.close(fig)


@lru_cache(maxsize=2)
def report_fonts(zh: bool):
    """Share report faces with figures, with a sturdier sans for small plot labels."""
    installed = {face.name for face in font_manager.fontManager.ttflist}
    files = []
    if "Latin Modern Roman" not in installed:
        files.extend(("lmroman10-regular.otf", "lmroman12-bold.otf"))
    if "Latin Modern Sans" not in installed:
        files.extend(("lmsans10-regular.otf", "lmsans10-bold.otf"))
    if zh and installed.isdisjoint(("SimSun", "FandolSong")):
        files.append("FandolSong-Regular.otf")
    if zh and installed.isdisjoint(("SimHei", "FandolHei")):
        files.append("FandolHei-Regular.otf")

    lookup = shutil.which("kpsewhich")
    if lookup:
        for file in files:
            match = subprocess.run([lookup, file], capture_output=True, text=True, check=False)
            path = Path(match.stdout.strip())
            if match.returncode == 0 and path.is_file():
                font_manager.fontManager.addfont(path)

    installed = {face.name for face in font_manager.fontManager.ttflist}
    roman = "Latin Modern Roman" if "Latin Modern Roman" in installed else "DejaVu Serif"
    sans = "Latin Modern Sans" if "Latin Modern Sans" in installed else "DejaVu Sans"
    if zh:
        hei = next((font for font in ("SimHei", "FandolHei", "Noto Sans CJK SC") if font in installed), "sans-serif")
        song = next((font for font in ("SimSun", "FandolSong", "Noto Serif CJK SC") if font in installed), "serif")
        return font_manager.FontProperties(family=hei), font_manager.FontProperties(family=[roman, song]), [sans, hei]
    roman_families = [roman, "DejaVu Serif"] if roman != "DejaVu Serif" else [roman]
    return (font_manager.FontProperties(family=roman_families, weight="bold"),
            font_manager.FontProperties(family=roman_families), [sans])


# ---------------------------------------------------------------------------
# Figure 0: Motivation — agents improve code, and the resulting program chats offline
# ---------------------------------------------------------------------------
def make_fig0_motivation(zh: bool = False):
    heading, body, _ = report_fonts(zh)
    replay = plt.imread(BASE_DIR / "assets" / "motivation_replay.png")
    height, width = replay.shape[:2]
    paper, slate, muted = "#faf9f7", "#3d4a5c", "#616a74"
    screenshot_x, screenshot_width = 4.46, 8.12
    screenshot_height = screenshot_width * height / width

    # StyleKit Korean Minimal, scoped to the opening figure.
    fig = plt.figure(figsize=(12.8, screenshot_height + 0.17), dpi=300, facecolor=paper)
    ax = fig.add_axes([0.01, 0.01, 0.98, 0.98])
    ax.set_xlim(0, 12.74)
    ax.set_ylim(0, screenshot_height + 0.10)
    ax.axis("off")
    ax.imshow(replay,
              extent=(screenshot_x, screenshot_x + screenshot_width, 0.05, 0.05 + screenshot_height),
              aspect="auto", interpolation="none")

    ax.text(0.40, 3.26, "开发阶段 · RSI" if zh else "Development · RSI",
            fontproperties=body, fontsize=11.2, color=muted, va="center")
    ax.text(0.40, 2.90, "从空白程序开始" if zh else "Start with a stub",
            fontproperties=heading, fontsize=23, color=slate, va="center")

    # Blush marks failed tests. Sage marks the edits that pass.
    card_x, card_width, card_height = 0.66, 3.21, 0.51
    centers = (2.24, 1.48, 0.72)
    steps = (
        ("?", "看程序答错了什么" if zh else "Read the failed tests", "#f7eeee", "#eedcde"),
        ("</>", "Agent 用大模型改代码" if zh else "Agents edit with a model", "#ffffff", "#f3e9dd"),
        ("✓", "重跑测试，通过才保留" if zh else "Retest, keep passing edits", "#e4eeea", "#d1e3da"),
    )

    # Send the kept code to another round, or use it to answer offline.
    loop_x, loop_y = 0.28, 0.25
    ax.plot((2.26, 2.26, loop_x, loop_x),
            (centers[-1] - card_height / 2, loop_y, loop_y, centers[0]),
            color="#83988e", lw=0.95, linestyle=(0, (2.5, 2)), dash_joinstyle="round")
    ax.annotate("", xy=(card_x, centers[0]), xytext=(loop_x, centers[0]),
                arrowprops=dict(arrowstyle="->", lw=0.95, color="#83988e", mutation_scale=10))
    ax.text(1.27, loop_y, "再来一轮" if zh else "Next round", fontproperties=body, fontsize=9.7, color="#4c655b",
            va="center", ha="center", bbox=dict(facecolor=paper, edgecolor="none", pad=1.2))
    for upper, lower in zip(centers, centers[1:]):
        ax.annotate("", xy=(2.33, lower + 0.29), xytext=(2.33, upper - 0.28),
                    arrowprops=dict(arrowstyle="->", lw=0.80, color="#829099", mutation_scale=9))

    for center, (symbol, label, surface, badge) in zip(centers, steps):
        ax.add_patch(mpatches.FancyBboxPatch(
            (card_x, center - card_height / 2), card_width, card_height,
            boxstyle="round,pad=0.025,rounding_size=0.13",
            facecolor=surface, edgecolor="#dce0de", linewidth=0.6, zorder=2,
        ))
        ax.add_patch(mpatches.Circle((card_x + 0.33, center), 0.165,
                                     facecolor=badge, edgecolor="none", zorder=3))
        ax.text(card_x + 0.33, center, symbol,
                fontfamily="DejaVu Sans", fontsize=10.2 if symbol == "</>" else 12,
                color=slate, ha="center", va="center", zorder=4)
        ax.text(card_x + 0.62, center, label, fontproperties=body, fontsize=14.0, color="#2d3948", va="center", zorder=4)

    ax.annotate("", xy=(4.37, centers[-1]), xytext=(card_x + card_width + 0.07, centers[-1]),
                arrowprops=dict(arrowstyle="->", lw=1.1, color="#4c655b", mutation_scale=13))
    save_both(fig, "fig0_motivation", zh)


# ---------------------------------------------------------------------------
# Figure 1: Visual System Pipeline (a), Turn-Slice Filter (b), & 5-Tier Score Competition (c)
# Minimal connector lines: no orthogonal multi-segment branches or diagonal fan-lines.
# ---------------------------------------------------------------------------
def make_fig1_overview(zh: bool = False):
    """Method block diagram: (a) multi-agent development loop; (b) evolved bot runtime."""
    heading, _ = set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.7), dpi=300)

    # ======================= (a) Development loop =======================
    ax = fig.add_axes([0.005, 0.53, 0.99, 0.46])
    ax.set_xlim(0, 12.8)
    ax.set_ylim(0, 3.3)
    ax.axis("off")

    ax.text(0.05, 3.26, "a", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax.text(0.32, 3.24,
            "多 Agent 自动改代码流程" if zh else "Multi-agent coding loop",
            fontproperties=heading, fontsize=9.4, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax.text(12.74, 3.24,
            "34 轮 · 260 次请求 · 32/34 轮保留" if zh else "34 rounds · 260 requests · 32/34 kept",
            fontsize=7.6, color=INK_MUTED, ha="right", va="top")

    def card(x, y, w, h, title, lines, face=BG_PAPER, tcol=SLATE_1):
        draw_card(ax, x, y, w, h, face)
        ax.text(x + 0.14, y + h - 0.13, title, fontsize=8.1, fontweight="bold",
                color=tcol, ha="left", va="top", zorder=4)
        for i, line in enumerate(lines):
            ax.text(x + 0.14, y + h - 0.37 - i * 0.205, line, fontsize=6.8,
                    color=INK_MID, ha="left", va="top", zorder=4)

    def arrow(x1, y1, x2, y2, color=SLATE_1):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.13,head_length=0.19",
                                    lw=1.0, color=color, shrinkA=0, shrinkB=0), zorder=1)

    # Step 1: public development data
    card(0.12, 1.72, 2.10, 0.92,
         "开发集（公开）" if zh else "Dev set (public)",
         ["240 道对话 + 45 个四轮检查" if zh else "240 dialogues + 45 4-turn checks",
          "从空壳 B0（0/240）开始" if zh else "Starts from stub B0 (0/240)"])

    # Step 2: error dispatch
    card(2.42, 1.72, 2.00, 0.92,
         "错题分配" if zh else "Error routing",
         ["按失败类型生成任务" if zh else "Group failures by type",
          "只交给对应模块" if zh else "Only the owning module"], face=CARD_INPUT)

    # Step 3: six agents
    draw_card(ax, 4.62, 1.52, 3.86, 1.14, CARD_SAND, zorder=1)
    ax.text(4.76, 2.58,
            "6 个编码 Agent（各改自己的模块目录）" if zh else "6 coding agents (each owns its module folder)",
            fontsize=8.1, fontweight="bold", color=SLATE_1, ha="left", va="top", zorder=4)
    ax.text(4.76, 2.36,
            "4 个任务同时进行 · 每任务 8 次请求 · 每轮重跑全部开发题" if zh
            else "4 tasks at once · 8 requests each · full dev rerun",
            fontsize=6.5, color=INK_MID, ha="left", va="top", zorder=4)

    lanes = (["状态提取", "默认接话", "追问承接", "常识问答", "算账推理", "格式拟稿"] if zh
             else ["dialogue_state", "answer_routing", "followup", "knowledge", "reasoning", "formatting"])
    for i, lane in enumerate(lanes):
        cx = 4.76 + (i % 3) * 1.22
        cy = 2.00 if i < 3 else 1.64
        draw_card(ax, cx, cy, 1.14, 0.28, to_rgba(BG_PAPER, 0.76), radius=0.08, zorder=3)
        ax.text(cx + 0.57, cy + 0.14, lane, fontsize=7.4 if zh else 6.1,
                color=INK_DARK, ha="center", va="center", zorder=4)

    # Step 4: gate
    card(8.68, 1.72, 1.50, 0.92,
         "自检 + 防退步检查" if zh else "Checks before keeping",
         ["重跑全部开发题" if zh else "Rerun every dev item",
          "旧题变错即撤回" if zh else "Any old break reverts"], face=CARD_SAGE)
    ax.text(9.43, 1.84,
            "保留 32 · 退回 1" if zh else "kept 32 · reverted 1",
            fontsize=6.5, color=INK_MUTED, ha="center", va="center", zorder=4)

    arrow(2.24, 2.18, 2.40, 2.18)
    arrow(4.44, 2.18, 4.60, 2.18)
    arrow(8.50, 2.18, 8.66, 2.18)

    # Kept path with milestone scores
    draw_card(ax, 0.12, 0.32, 10.06, 0.82, CARD_PAPER, zorder=1)
    ax.text(0.26, 1.04,
            "版本推进：B0 → R35（开发集整题通过数）" if zh
            else "Kept path B0 → R35 (dev dialogues passed)",
            fontsize=7.3, fontweight="bold", color=SLATE_1, ha="left", va="top", zorder=4)
    milestones = [("B0", "0/240"), ("R04", "16/240"), ("R13", "51/240"),
                  ("R22", "80/240"), ("R35", "130/240")]
    fills = (BG_PAPER, to_rgba(DATA_BLUE, 0.08), to_rgba(DATA_BLUE, 0.14),
             to_rgba(DATA_BLUE, 0.23), CARD_SAGE)
    for i, ((lbl, score), fill) in enumerate(zip(milestones, fills)):
        mx = 0.30 + i * 1.96
        draw_card(ax, mx, 0.46, 1.80, 0.32, fill, radius=0.09, zorder=3)
        ax.text(mx + 0.90, 0.62, f"{lbl} ({score})", fontsize=7.1, fontweight="bold",
                color=ACCENT_TEAL if lbl == "R35" else SLATE_1, ha="center", va="center", zorder=4)

    # Loop-back arrow: kept version starts next round
    ax.plot([9.43, 9.43, 3.42, 3.42], [1.72, 1.42, 1.42, 1.70], color=SLATE_2, lw=0.9, zorder=1)
    ax.annotate("", xy=(3.42, 1.71), xytext=(3.42, 1.48),
                arrowprops=dict(arrowstyle="-|>,head_width=0.13,head_length=0.19",
                                lw=0.9, color=SLATE_2, shrinkA=0, shrinkB=0), zorder=1)
    ax.text(6.30, 1.45,
            "通过的版本进入下一轮" if zh else "Kept version starts the next round",
            fontsize=6.6, color=INK_MID, ha="center", va="center", zorder=5,
            bbox=dict(boxstyle="round,pad=1.6", facecolor=BG_PAPER, edgecolor="none"))

    # Sealed splits column
    ax.add_patch(mpatches.Rectangle((10.40, 0.30), 2.33, 2.38, facecolor="none",
                 edgecolor=SLATE_3, lw=0.8, ls=(0, (3, 3)), zorder=1))
    ax.text(10.54, 2.56,
            "开发期间封存" if zh else "Sealed while coding",
            fontsize=8.1, fontweight="bold", color=SLATE_1, ha="left", va="top", zorder=4)
    ax.text(10.54, 2.41,
            "锁定后各运行一次" if zh else "Each runs once after lock",
            fontsize=6.5, color=INK_MID, ha="left", va="top", zorder=4)

    card(10.54, 1.54, 2.04, 0.72,
         "验证集 96 题" if zh else "Validation 96",
         ["开发后运行一次" if zh else "Run once after coding",
          "用于选最终版本" if zh else "Selects final version"])
    card(10.54, 0.56, 2.04, 0.72,
         "测试集 96 题" if zh else "Test 96",
         ["锁定后盲测一次" if zh else "One blind run after lock",
          "整题 34/96 通过" if zh else "Passed 34/96"],
         face=CARD_SAGE, tcol=ACCENT_TEAL)
    ax.annotate("", xy=(11.56, 1.30), xytext=(11.56, 1.52),
                arrowprops=dict(arrowstyle="-|>,head_width=0.13,head_length=0.19",
                                lw=1.0, color=ACCENT_TEAL, shrinkA=0, shrinkB=0), zorder=2)
    ax.text(10.54, 0.43,
            "Agent 无法读取" if zh else "Agents cannot read these",
            fontsize=6.3, color=INK_MUTED, ha="left", va="top", zorder=4)

    # ======================= (b) Evolved bot =======================
    axb = fig.add_axes([0.005, 0.02, 0.99, 0.47])
    axb.set_xlim(0, 12.8)
    axb.set_ylim(0, 2.4)
    axb.axis("off")

    axb.text(0.05, 2.34, "b", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    axb.text(0.32, 2.32,
             "改进后的对话程序（纯标准库、离线运行）" if zh
             else "Improved chatbot (standard library only, offline)",
             fontproperties=heading, fontsize=9.4, fontweight="bold", color=INK_DARK, ha="left", va="top")
    axb.text(12.74, 2.32,
             "26 个文件 · 2,612 行 · 无模型、无网络" if zh
             else "26 files · 2,612 lines · no model, no network",
             fontsize=7.6, color=INK_MUTED, ha="right", va="top")

    def bcard(x, y, w, h, title, lines, face=BG_PAPER):
        draw_card(axb, x, y, w, h, face)
        axb.text(x + 0.14, y + h - 0.13, title, fontsize=8.0, fontweight="bold",
                 color=SLATE_1, ha="left", va="top", zorder=4)
        for i, line in enumerate(lines):
            axb.text(x + 0.14, y + h - 0.39 - i * 0.21, line, fontsize=6.7,
                     color=INK_MID, ha="left", va="top", zorder=4)

    bcard(0.12, 0.78, 1.72, 0.86,
          "对话历史" if zh else "Dialogue history",
          ["用户与程序交替发言" if zh else "Alternating user/bot turns",
           "每轮追加一句" if zh else "Appended each round"], face=CARD_INPUT)

    bcard(2.06, 0.78, 2.56, 0.86,
          "1 状态提取 bot/memory.py" if zh else "1 State extraction (memory.py)",
          ["只读用户发言，跳过旧回复" if zh else "User turns only, skip old replies",
           "金额、门槛、限制、最新改动" if zh else "Amounts, limits, latest revisions"])

    draw_card(axb, 4.90, 0.62, 5.20, 1.16, CARD_SAND, zorder=1)
    axb.text(5.04, 1.68,
             "2 五个回答模块并行打分" if zh else "2 Five answer modules score in parallel",
             fontsize=8.0, fontweight="bold", color=SLATE_1, ha="left", va="top", zorder=4)
    axb.text(5.04, 1.51,
             "各返回（分数, 回复）或空；最高分胜出" if zh
             else "Each returns (score, reply) or None; highest score wins",
             fontsize=6.5, color=INK_MID, ha="left", va="top", zorder=4)

    mods = (["格式拟稿", "算账推理", "追问承接", "常识问答", "默认接话"] if zh
            else ["formatting", "reasoning", "followup", "knowledge", "answer_routing"])
    for i, mod in enumerate(mods):
        mx = 5.04 + i * 1.00
        draw_card(axb, mx, 1.02, 0.92, 0.30, to_rgba(BG_PAPER, 0.76), radius=0.08, zorder=3)
        axb.text(mx + 0.46, 1.17, mod, fontsize=7.1 if zh else 5.9,
                 color=INK_DARK, ha="center", va="center", zorder=4)

    bcard(10.38, 0.78, 2.34, 0.86,
          "3 主入口 bot/bot.py" if zh else "3 Entry bot/bot.py",
          ["取最高分作为回复" if zh else "Highest score becomes the reply",
           "无命中则 0.15 分保底" if zh else "0.15 fallback if none"], face=CARD_SAGE)

    def barrow(x1, y1, x2, y2):
        axb.annotate("", xy=(x2, y2), xytext=(x1, y1),
                     arrowprops=dict(arrowstyle="-|>,head_width=0.13,head_length=0.19",
                                     lw=1.0, color=SLATE_1, shrinkA=0, shrinkB=0), zorder=1)

    barrow(1.86, 1.21, 2.04, 1.21)
    barrow(4.64, 1.21, 4.88, 1.21)
    barrow(10.12, 1.21, 10.36, 1.21)

    axb.text(0.12, 0.36,
             "运行时只执行导出的 Python 代码：不调用模型、不联网、不加载权重。" if zh
             else "Runtime executes exported Python only: no model call, no network, no weights.",
             fontsize=7.1, color=INK_MID, ha="left", va="center", zorder=4)

    save_both(fig, "fig1_overview", zh)


def make_fig2_dataset(zh: bool = False):
    heading, prose = set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.7), dpi=300)

    ax_a = fig.add_axes([0.08, 0.52, 0.40, 0.38])
    ax_a.text(-0.20, 1.18, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.14, 1.17,
              "三套题库的真实题量规模与三类题型构成（共 432 题）" if zh
              else "True-Scale Split Sizes & 3-Category Proportions (432 Dialogues)",
              transform=ax_a.transAxes, fontproperties=heading, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    splits_y = np.arange(3)
    m_counts = np.array([120, 48, 48])
    o_counts = np.array([75, 30, 30])
    e_counts = np.array([45, 18, 18])

    l1 = "多轮对话 (50%)" if zh else "Multi-Turn (50%)"
    l2 = "单轮客观 (31.25%)" if zh else "Objective (31.25%)"
    l3 = "日常交流 (18.75%)" if zh else "Everyday (18.75%)"

    split_styles = ((to_rgba(SLATE_1, 0.90), SLATE_1),
                    (to_rgba(DATA_BLUE, 0.24), DATA_BLUE), (CARD_SAGE, ACCENT_TEAL))
    starts = (0, m_counts, m_counts + o_counts)
    for counts, left, label, (face, edge) in zip((m_counts, o_counts, e_counts), starts, (l1, l2, l3), split_styles):
        ax_a.barh(splits_y, counts, left=left, height=0.52, facecolor=face, edgecolor=edge, lw=0.8, label=label)

    for i, (mc, oc, ec) in enumerate(zip(m_counts, o_counts, e_counts)):
        tot = mc + oc + ec
        kps = [388, 149, 146][i]
        ax_a.text(mc / 2, i, f"{mc}", fontsize=7.5, fontweight="bold", color="#FFFFFF", ha="center", va="center")
        ax_a.text(mc + oc / 2, i, f"{oc}", fontsize=7.5, fontweight="bold", color=INK_DARK, ha="center", va="center")
        ax_a.text(mc + oc + ec / 2, i, f"{ec}", fontsize=7.3, fontweight="bold", color=INK_DARK, ha="center", va="center")
        lbl_end = f"共 {tot} 题（{kps} 个得分点）" if zh else f"{tot} items ({kps} scoring points)"
        ax_a.text(tot + 5, i, lbl_end, fontsize=7.5, fontweight="bold", color=INK_DARK, ha="left", va="center")

    ax_a.set_yticks(splits_y)
    ax_a.set_yticklabels(["开发集\n(公开改代码)", "验证集\n(开发后选版)", "测试集\n(最终考新题)"] if zh
                         else ["Development\n(Public coding)", "Validation\n(Pick snapshot)", "Test Set\n(Final blind)"],
                         fontsize=7.8, fontweight="bold", color=INK_DARK)
    ax_a.invert_yaxis()
    ax_a.set_xlim(0, 315)
    ax_a.set_xlabel("主评测题目数量（道）" if zh else "Number of Benchmark Dialogues", fontsize=7.8, color=INK_MID)
    clean_axes(ax_a, grid_axis="none")
    ax_a.legend(loc="lower right", frameon=False, fontsize=8.6)

    ax_a2 = fig.add_axes([0.01, 0.04, 0.47, 0.36])
    ax_a2.set_xlim(0, 6.0)
    ax_a2.set_ylim(0, 2.1)
    ax_a2.axis("off")

    hdr_a2 = "14 类细分题目的题量分布（开发集 / 验证集 / 测试集每类题数完全同比例）：" if zh else "Exact Item Counts Across All 14 Question Types (Dev / Val / Test):"
    ax_a2.text(0.05, 1.92, hdr_a2, fontsize=7.8, fontweight="bold", color=INK_DARK, ha="left", va="center")

    if zh:
        groups_a2 = [
            ("多轮对话（6 类正反两问题）", "每类：开发 20 题(10对)｜验证 8 题(4对)｜测试 8 题(4对)",
             "追问缺失条件 · 代词指代 · 遵守限制 · 跨轮算总账 · 中途改主意 · 换语气改写"),
            ("单轮客观（5 类事实与规则题）", "每类：开发 15 题｜验证 6 题｜测试 6 题",
             "材料信息提取 · 单轮算术 · 格式转换 · 生活与科学常识 · 指出问题哪里不明"),
            ("日常交流（3 类开放题 + 四轮测试）", "每类：开发 15 题｜验证 6 题｜测试 6 题（另含 45 个连续四轮测试）",
             "朋友倾诉安慰 · 居家收纳建议 · 写通知与请假条"),
        ]
    else:
        groups_a2 = [
            ("Multi-Turn (6 Paired A/B Types)", "Per type: 20 Dev (10 pairs) | 8 Val (4 pairs) | 8 Test (4 pairs)",
             "Ask missing info · Pronouns · Constraints · Multi-turn sum · Change mind · Tone rewrite"),
            ("Objective (5 Factual/Rule Types)", "Per type: 15 Dev | 6 Val | 6 Test",
             "Extract facts · Single math · Format conversion · General knowledge · Spot ambiguity"),
            ("Everyday (3 Open Types + Live)", "Per type: 15 Dev | 6 Val | 6 Test (+45 4-turn live checks)",
             "Comforting a friend · Home tidying tips · Write notice / leave note"),
        ]

    for idx, (g_name, g_cnt, g_items) in enumerate(groups_a2):
        gy = 1.48 - idx * 0.56
        face, edge = split_styles[idx]
        ax_a2.add_patch(mpatches.Rectangle((0.05, gy - 0.16), 0.10, 0.38, facecolor=face, edgecolor=edge, lw=0.7))
        ax_a2.text(0.22, gy + 0.10, g_name, fontsize=7.5, fontweight="bold", color=INK_DARK, ha="left", va="center")
        ax_a2.text(2.45, gy + 0.10, g_cnt, fontsize=7.0, fontweight="bold", color=SLATE_1 if idx == 0 else INK_MID, ha="left", va="center")
        ax_a2.text(0.22, gy - 0.10, g_items, fontsize=7.0, color=INK_MID, ha="left", va="center")

    # Panel b (Right): Paired A/B Tree & Strategy Payoff Matrix
    ax_b = fig.add_axes([0.52, 0.04, 0.47, 0.86])
    ax_b.set_xlim(0, 6.2)
    ax_b.set_ylim(0, 4.4)
    ax_b.axis("off")

    ax_b.text(0.02, 4.28, "b", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_b.text(0.28, 4.26,
              "同一场景的正反两问与判分方式" if zh
              else "Paired Opposite Questions and How They Are Scored",
              fontproperties=heading, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    draw_card(ax_b, 0.05, 2.55, 2.15, 1.25, CARD_SAND, radius=0.14)
    if zh:
        ax_b.text(1.12, 3.60, "相同的对话前半段", fontsize=7.8, fontweight="bold", color=INK_DARK, ha="center", va="center")
        ax_b.text(0.16, 3.12, "用户：「满 150 减 30，\n        先买 128 元猫粮」\n程序：「还差 22 元满 150。」",
                  fontproperties=prose, fontsize=7.6, color=INK_DARK, ha="left", va="center", linespacing=1.35)
    else:
        ax_b.text(1.12, 3.60, "Shared Dialogue Stem", fontsize=7.8, fontweight="bold", color=INK_DARK, ha="center", va="center")
        ax_b.text(0.16, 3.12, "User: 'Spend 150 save 30;\n       first item 128 RMB'\nBot:  '22 RMB short of 150.'",
                  fontproperties=prose, fontsize=7.6, color=INK_DARK, ha="left", va="center", linespacing=1.35)

    draw_card(ax_b, 2.65, 3.25, 3.45, 0.72, CARD_INPUT, radius=0.13)
    draw_card(ax_b, 2.65, 2.35, 3.45, 0.72, CARD_INPUT, radius=0.13)

    ax_b.annotate("", xy=(2.63, 3.61), xytext=(2.22, 3.30),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.22", lw=0.95, color=SLATE_1))
    ax_b.annotate("", xy=(2.63, 2.71), xytext=(2.22, 3.02),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.22", lw=0.95, color=SLATE_2))

    if zh:
        ax_b.text(2.78, 3.77, "正问（凑够满减）：「再加 32 元猫砂，实付？」", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 3.45, "必须答出 130 元   ｜   不能出现 160 元、未达", fontsize=7.1, color=INK_MID, ha="left", va="center")
        ax_b.text(2.78, 2.87, "反问（未达满减）：「再加 18 元逗猫棒，实付？」", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 2.55, "必须答出 146 元   ｜   不能出现 116 元、满减后", fontsize=7.1, color=INK_MID, ha="left", va="center")
    else:
        ax_b.text(2.78, 3.77, "Question A (Meets 150): 'Add 32 RMB litter; net pay?'", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 3.45, "[Must hit] 130 RMB   |   [Forbidden] 160 RMB, short", fontsize=7.1, color=INK_MID, ha="left", va="center")
        ax_b.text(2.78, 2.87, "Question B (Below 150): 'Add 18 RMB toy; net pay?'", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 2.55, "[Must hit] 146 RMB   |   [Forbidden] 116 RMB, after discount", fontsize=7.1, color=INK_MID, ha="left", va="center")

    ax_b.text(0.05, 2.04,
              "三种答法在同一组正反两问上的得分：" if zh else "How Three Answering Strategies Score on One Question Pair:",
              fontsize=7.8, fontweight="bold", color=INK_DARK, ha="left", va="center")

    mx_cols = [0.05, 2.35, 3.55, 4.75, 6.10]
    ax_b.plot([mx_cols[0], mx_cols[-1]], [1.84, 1.84], color=INK_DARK, lw=0.9)
    ax_b.plot([mx_cols[0], mx_cols[-1]], [1.52, 1.52], color=RULE_BORDER, lw=0.7)

    m_hdrs = ["程序作答方式", "正问判分", "反问判分", "整组配对得分"] if zh else ["Answering Strategy", "Question A", "Question B", "Pair Score"]
    for ci, h_txt in enumerate(m_hdrs):
        ax_b.text(mx_cols[ci] + 0.08, 1.68, h_txt, fontsize=7.3, fontweight="bold", color=INK_DARK, ha="left", va="center")

    if zh:
        m_rows = [
            ("1. 只背单边答案（固定答 130 元）", "通过 (答对)", "失分 (算错)", "0 分（只对一问）", INK_MID, BG_PAPER),
            ("2. 堆砌正反两词（写 130 或 146 元）", "否决 (含禁词)", "否决 (含禁词)", "0 分（双边否决）", INK_MID, BG_PANEL),
            ("3. 提取数字并判断满减门槛", "通过 (130元)", "通过 (146元)", "1 分（两问全对）", ACCENT_TEAL, CARD_SAGE),
        ]
    else:
        m_rows = [
            ("1. Memorize one side (always '130')", "Pass (Hit)", "Fail (Wrong)", "0 pt (Half-pair)", INK_MID, BG_PAPER),
            ("2. Stuff both ('130 or 146 RMB')", "Vetoed (Forbidden)", "Vetoed (Forbidden)", "0 pt (Both vetoed)", INK_MID, BG_PANEL),
            ("3. Parse numbers & threshold rule", "Pass (130 RMB)", "Pass (146 RMB)", "1 pt (Full pair)", ACCENT_TEAL, CARD_SAGE),
        ]

    for ri, (s_name, r_a, r_b, r_pair, r_col, r_bg) in enumerate(m_rows):
        y_top = 1.52 - ri * 0.44
        y_bot = y_top - 0.44
        ax_b.add_patch(mpatches.Rectangle((mx_cols[0], y_bot), mx_cols[-1] - mx_cols[0], 0.44, facecolor=r_bg, edgecolor="none"))
        if ri == 2:
            ax_b.plot([mx_cols[0], mx_cols[-1]], [y_bot, y_bot], color=INK_DARK, lw=0.9)
        ax_b.text(mx_cols[0] + 0.08, y_bot + 0.22, s_name, fontsize=7.1, fontweight="bold" if ri == 2 else "normal", color=INK_DARK, ha="left", va="center")
        ok_a = ("通过" in r_a) or ("Pass" in r_a)
        ok_b = ("通过" in r_b) or ("Pass" in r_b)
        ax_b.text(mx_cols[1] + 0.08, y_bot + 0.22, r_a, fontsize=7.0, fontweight="bold" if ok_a else "normal",
                  color=INK_DARK if ok_a else INK_MID, ha="left", va="center")
        ax_b.text(mx_cols[2] + 0.08, y_bot + 0.22, r_b, fontsize=7.0, fontweight="bold" if ok_b else "normal",
                  color=INK_DARK if ok_b else INK_MID, ha="left", va="center")
        ax_b.text(mx_cols[3] + 0.08, y_bot + 0.22, r_pair, fontsize=7.2, fontweight="bold", color=r_col, ha="left", va="center")

    save_both(fig, "fig2_dataset", zh)


# ---------------------------------------------------------------------------
# Figure 3: Clean 2-Panel Trajectory (Direct labels, markers and line patterns)
#   Panel a: Dialogue Pass Rate across Development, Validation, and Test (3 series)
#   Panel b: Keypoint Hit Rate across Development, Validation, and Test (3 series)
# ---------------------------------------------------------------------------
def make_fig3_trajectory(zh: bool = False):
    heading, _ = set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.3), dpi=300)

    ax1 = fig.add_axes([0.055, 0.16, 0.415, 0.72])
    ax2 = fig.add_axes([0.555, 0.16, 0.415, 0.72])

    ax1.text(-0.12, 1.12, "a", transform=ax1.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax1.text(-0.06, 1.11,
             "整题通过率曲线（开发集 / 验证集 / 测试集）" if zh
             else "Dialogue Pass Rate (Development / Validation / Test)",
             transform=ax1.transAxes, fontproperties=heading, fontsize=9.2, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax2.text(-0.12, 1.12, "b", transform=ax2.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax2.text(-0.06, 1.11,
             "得分点命中率曲线（开发集 / 验证集 / 测试集）" if zh
             else "Scoring-Point Hit Rate (Development / Validation / Test)",
             transform=ax2.transAxes, fontproperties=heading, fontsize=9.2, fontweight="bold", color=INK_DARK, ha="left", va="top")

    reqs     = np.array([r["cum_requests"] for r in TRAJ])
    dev_pass = np.array([r["dev_passed"] / 240.0 * 100 for r in TRAJ])
    val_pass = np.array([r["val_passed"] / 96.0 * 100 for r in TRAJ])
    tst_pass = np.array([r["test_passed"] / 96.0 * 100 for r in TRAJ])

    dev_kp   = np.array([r["dev_keypoints"] / 388.0 * 100 for r in TRAJ])
    val_kp   = np.array([r["val_keypoints"] / 149.0 * 100 for r in TRAJ])
    tst_kp   = np.array([r["test_keypoints"] / 146.0 * 100 for r in TRAJ])

    # ---- Panel a: Three series (Dev Pass, Test Pass, Val Pass) ----
    ax1.axvspan(157, 260, color=BG_PANEL, zorder=0)
    ax1.axvline(157, color=SLATE_3, lw=0.9, ls="--", zorder=1)
    ax1.text(155, 58.5, "R22（157 次请求）\n之后差距扩大" if zh else "R22 (157 reqs)\ngap widens after",
             fontsize=6.8, fontweight="bold", color=INK_MID, ha="right", va="top")

    ax1.plot(reqs, dev_pass, color=SLATE_1,     lw=1.8, marker="o", markersize=3.0, markevery=4, zorder=4)
    ax1.plot(reqs, tst_pass, color=ACCENT_TEAL, lw=2.3, ls="--", marker="D", markersize=3.6, markevery=4, zorder=5)
    ax1.plot(reqs, val_pass, color=SLATE_2,     lw=1.6, ls=":", marker="s", markersize=3.0, markevery=4, zorder=3)

    # Key event callouts on Panel a
    r04_req, r04_y = TRAJ[3]["cum_requests"], dev_pass[3]
    ax1.scatter([r04_req], [r04_y], color=SLATE_1, s=36, zorder=6)
    ax1.annotate("R04：45个四轮测试全过" if zh else "R04: 45/45 4-turn checks",
                 xy=(r04_req, r04_y), xytext=(4, 28.5),
                 fontsize=7.0, color=SLATE_1, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=SLATE_1, lw=0.85))

    r06_req, r06_y = TRAJ[5]["cum_requests"], dev_pass[5]
    ax1.scatter([r06_req], [r06_y], color=SIGNAL_RED, s=46, marker="x", lw=1.8, zorder=7)
    ax1.annotate("R06*：改错 1 道旧题被撤回" if zh else "R06*: Reverted (1 broken)",
                 xy=(r06_req, r06_y), xytext=(r06_req + 18, 2.5),
                 fontsize=7.0, color=SIGNAL_RED, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=SIGNAL_RED, lw=0.85))

    def label_endpoints(ax, series, labels):
        styles = ((SLATE_1, "o", 0), (ACCENT_TEAL, "D", 3.3), (SLATE_2, "s", -3.3))
        for values, label, (color, marker, offset) in zip(series, labels, styles):
            endpoint = (reqs[-1], values[-1])
            ax.scatter(*endpoint, color=color, marker=marker, s=22, edgecolor=BG_PAPER,
                       linewidth=0.55, zorder=8)
            ax.annotate(label, xy=endpoint, xytext=(reqs[-1] + 10, values[-1] + offset),
                        fontsize=7.7, fontweight="bold" if marker != "s" else "normal",
                        color=color, va="center",
                        arrowprops=dict(arrowstyle="-", color=color, lw=0.75, shrinkA=2, shrinkB=3))

    label_endpoints(ax1, (dev_pass, tst_pass, val_pass),
                    ("开发集 54.2%\n(130/240)", "测试集 35.4%\n(34/96)", "验证集 32.3%\n(31/96)") if zh else
                    ("Dev 54.2%\n(130/240)", "Test 35.4%\n(34/96)", "Val 32.3%\n(31/96)"))

    ax1.set_xlim(-5, 325)
    ax1.set_ylim(-2, 62)
    ax1.set_xticks([0, 50, 100, 157, 200, 260])
    ax1.set_xticklabels(["0\n(B0)", "50\n(R08)", "100\n(R14)", "157\n(R22)", "200\n(R28)", "260\n(R35)"], fontsize=7.5)
    ax1.set_xlabel("累计调用大模型请求次数（对应轮次）" if zh else "Cumulative Model Requests (with round)", fontsize=8.0, color=INK_DARK)
    ax1.set_ylabel("整题通过率 (%)" if zh else "Dialogue Pass Rate (%)", fontsize=8.2, color=INK_DARK)
    clean_axes(ax1, grid_axis="y")
    ax1.spines["bottom"].set_bounds(0, 260)
    ax1.spines["left"].set_bounds(0, 60)

    # ---- Panel b: Three series (Dev Keypoints, Test Keypoints, Val Keypoints) ----
    ax2.axvspan(157, 260, color=BG_PANEL, zorder=0)
    ax2.axvline(157, color=SLATE_3, lw=0.9, ls="--", zorder=1)
    ax2.text(155, 64.5, "R22（157 次请求）\n得分点差距 0.8% → 12.2%" if zh else "R22 (157 reqs)\nscore-point gap 0.8% → 12.2%",
             fontsize=6.8, fontweight="bold", color=INK_MID, ha="right", va="top")

    ax2.plot(reqs, dev_kp, color=SLATE_1,     lw=1.8, marker="o", markersize=3.0, markevery=4, zorder=4)
    ax2.plot(reqs, tst_kp, color=ACCENT_TEAL, lw=2.3, ls="--", marker="D", markersize=3.6, markevery=4, zorder=5)
    ax2.plot(reqs, val_kp, color=SLATE_2,     lw=1.6, ls=":", marker="s", markersize=3.0, markevery=4, zorder=3)

    label_endpoints(ax2, (dev_kp, tst_kp, val_kp),
                    ("开发得分点 60.1%\n(233/388)", "测试得分点 47.9%\n(70/146)", "验证得分点 43.6%\n(65/149)") if zh else
                    ("Dev points 60.1%\n(233/388)", "Test KPs 47.9%\n(70/146)", "Val KPs 43.6%\n(65/149)"))

    ax2.set_xlim(-5, 325)
    ax2.set_ylim(-2, 68)
    ax2.set_xticks([0, 50, 100, 157, 200, 260])
    ax2.set_xticklabels(["0\n(B0)", "50\n(R08)", "100\n(R14)", "157\n(R22)", "200\n(R28)", "260\n(R35)"], fontsize=7.5)
    ax2.set_xlabel("累计调用大模型请求次数（对应轮次）" if zh else "Cumulative Model Requests (with round)", fontsize=8.0, color=INK_DARK)
    ax2.set_ylabel("得分点命中率 (%)" if zh else "Keypoint Hit Rate (%)", fontsize=8.2, color=INK_DARK)
    clean_axes(ax2, grid_axis="y")
    ax2.spines["bottom"].set_bounds(0, 260)
    ax2.spines["left"].set_bounds(0, 65)

    save_both(fig, "fig3_trajectory", zh)


# ---------------------------------------------------------------------------
# Figure 4: Dedicated Machine-Learning Error Curve & Scissor-Gap Diagnosis (a, b, c)
#   Panel a: ONLY 2 lines — Dev Error (100% -> 45.8%) vs. Test Error (100% -> 64.6%)
#   Panel b: Development pass rate minus test pass rate, in percentage points
#   Panel c: Early Co-Generalizing Rounds vs. Late Dev-Only Rounds (Bar Comparison)
# ---------------------------------------------------------------------------
def make_fig4_fitting_regime(zh: bool = False):
    heading, _ = set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.3), dpi=300)

    ax1 = fig.add_axes([0.055, 0.16, 0.270, 0.72])
    ax2 = fig.add_axes([0.390, 0.16, 0.255, 0.72])
    ax3 = fig.add_axes([0.745, 0.16, 0.240, 0.72])

    ax1.text(-0.18, 1.12, "a", transform=ax1.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax1.text(-0.10, 1.11,
             "误差曲线：开发集与测试集" if zh
             else "Error: Development vs. Test",
             transform=ax1.transAxes, fontproperties=heading, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax2.text(-0.18, 1.12, "b", transform=ax2.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax2.text(-0.10, 1.11,
             "开发集与测试集的通过率差距（Δ）" if zh
             else "Development − Test Pass-Rate Gap (Δ)",
             transform=ax2.transAxes, fontproperties=heading, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax3.text(-0.34, 1.12, "c", transform=ax3.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax3.text(-0.25, 1.11,
             "两边同时提高 vs 只有开发集提高" if zh
             else "Both Improve vs. Dev-Only",
             transform=ax3.transAxes, fontproperties=heading, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    reqs     = np.array([r["cum_requests"] for r in TRAJ])
    dev_counts = np.array([r["dev_passed"] for r in TRAJ])
    dev_pass = dev_counts / 240.0 * 100
    test_counts = np.array([r["test_passed"] for r in TRAJ])
    tst_pass = test_counts / 96.0 * 100
    dev_err  = 100.0 - dev_pass
    tst_err  = 100.0 - tst_pass
    gap_arr  = (dev_counts * 96 - test_counts * 240) * 100 / (240 * 96)
    r22_index = next(i for i, row in enumerate(TRAJ) if row["label"] == "R22")
    r22_requests, final_requests = reqs[r22_index], reqs[-1]
    r22_gap, final_gap = gap_arr[r22_index], gap_arr[-1]

    # ---- Panel a: ONLY 2 lines (Dev Error vs. Test Error) ----
    ax1.axvspan(r22_requests, final_requests, color=BG_PANEL, zorder=0)
    ax1.plot(reqs, tst_err, color=ACCENT_TEAL, lw=2.0, ls="--", label="测试集错误率 (64.6%)" if zh else "Test Error (64.6%)", zorder=4)
    ax1.plot(reqs, dev_err, color=SLATE_1,     lw=1.8, label="开发集错误率 (45.8%)" if zh else "Dev Error (45.8%)", zorder=3)

    if zh:
        ax1.text(130, 88, "事后回放中，\n测试错误率未反弹", fontsize=7.0, fontweight="bold", color=ACCENT_TEAL, ha="center", va="center")
        ax1.text(130, 26, "整体仍是欠拟合：\n开发集还有 45.8% 错题", fontsize=7.0, fontweight="bold", color=SLATE_1, ha="center", va="center")
    else:
        ax1.text(130, 88, "No test-error rebound\nin this replay", fontsize=7.0, fontweight="bold", color=ACCENT_TEAL, ha="center", va="center")
        ax1.text(130, 26, "Still underfit overall:\n45.8% dev error left", fontsize=7.0, fontweight="bold", color=SLATE_1, ha="center", va="center")

    ax1.set_xlim(0, 268)
    ax1.set_ylim(0, 105)
    ax1.set_xticks([0, 85, r22_requests, final_requests])
    ax1.set_xticklabels(["0\n(B0)", "85\n(R13)", "157\n(R22)", "260\n(R35)"], fontsize=7.3)
    ax1.set_xlabel("累计大模型请求次数" if zh else "Cumulative Model Requests", fontsize=7.8, color=INK_DARK)
    ax1.set_ylabel("错误率 = 100% − 通过率 (%)" if zh else "Error Rate = 100% − Pass Rate (%)", fontsize=7.8, color=INK_DARK)
    clean_axes(ax1, grid_axis="y")
    ax1.legend(loc="lower left", frameon=False, fontsize=8.3)

    # ---- Panel b: ONLY 1 line (Scissor Gap Delta) ----
    late = slice(r22_index, None)
    ax2.fill_between(reqs[late], 0, gap_arr[late], color=GAP_WASH, zorder=0)
    ax2.axvline(r22_requests, color=SLATE_3, lw=0.9, ls="--", zorder=2)
    ax2.plot(reqs, gap_arr, color=SLATE_1, lw=1.75, zorder=4)
    ax2.plot(reqs[late], gap_arr[late], color=GAP_INK, lw=2.05, zorder=5)
    ax2.scatter([r22_requests, final_requests], [r22_gap, final_gap],
                color=GAP_INK, marker="D", s=34, edgecolor=BG_PAPER, linewidth=0.8, zorder=6)
    ax2.text(
        202, 22.4,
        "第 22 轮至最终版\n差距总体扩大" if zh else "R22 to final\nGap widens overall",
        fontsize=7.0, fontweight="bold", color=INK_DARK, ha="center", va="center",
    )
    for point, label in (
        ((r22_requests, r22_gap), f"R22: {r22_gap:.1f}"),
        ((final_requests, final_gap), f"最终版：{final_gap:.1f}" if zh else f"Final: {final_gap:.1f}"),
    ):
        ax2.annotate(label, xy=point, xytext=(0, -11), textcoords="offset points",
                     fontsize=8.0, fontweight="bold", color=GAP_INK, ha="right", va="top",
                     bbox=dict(boxstyle="round,pad=0.24", facecolor=BG_PAPER, edgecolor=GAP_INK, linewidth=0.65),
                     arrowprops=dict(arrowstyle="-", color=GAP_INK, lw=0.7, shrinkA=1, shrinkB=3),
                     zorder=7)

    ax2.set_xlim(0, 268)
    ax2.set_ylim(-1, 25)
    ax2.set_xticks([0, 85, r22_requests, final_requests])
    ax2.set_xticklabels(["0\n(B0)", "85\n(R13)", "157\n(R22)", "260\n(R35)"], fontsize=7.3)
    ax2.set_xlabel("累计大模型请求次数" if zh else "Cumulative Model Requests", fontsize=7.8, color=INK_DARK)
    ax2.set_ylabel("开发集与测试集通过率差距（百分点）" if zh else "Dev − Test Pass-Rate Gap (percentage points)", fontsize=7.8, color=INK_DARK)
    clean_axes(ax2, grid_axis="y")

    # ---- Panel c: Early Co-Generalizing vs. Late Dev-Only Rounds ----
    lane_zh_map = {
        "answer_routing": "默认接话",
        "formatting": "格式拟稿",
        "followup": "追问承接",
        "reasoning": "算账时间",
        "knowledge": "常识问答",
    }
    selected_rounds = ["R04", "R13", "R19", "R22", "R27", "R30", "R35"]
    gains = []
    for i in range(1, len(TRAJ)):
        if TRAJ[i]["label"] in selected_rounds:
            d_dev = TRAJ[i]["dev_passed"] - TRAJ[i - 1]["dev_passed"]
            d_tst = TRAJ[i]["test_passed"] - TRAJ[i - 1]["test_passed"]
            gains.append((TRAJ[i]["label"], TRAJ[i]["lane"], d_dev, d_tst))

    y_idx = np.arange(len(gains))
    labels_g = [f"{g[0]} {lane_zh_map.get(g[1], g[1])}" if zh else f"{g[0]} ({g[1]})" for g in gains]
    dev_d = [g[2] for g in gains]
    tst_d = [g[3] for g in gains]

    ax3.axhspan(3.5, 6.5, color=BG_PANEL, zorder=0)
    ax3.barh(y_idx + 0.17, dev_d, height=0.34, facecolor=to_rgba(DATA_BLUE, 0.66), edgecolor=DATA_BLUE, lw=0.75, label="开发集新增" if zh else "Dev Gain")
    ax3.barh(y_idx - 0.17, tst_d, height=0.34, facecolor=CARD_SAGE, edgecolor=ACCENT_TEAL, lw=0.8,
             label="测试集新增" if zh else "Test Gain")

    for yi, (dd, td) in enumerate(zip(dev_d, tst_d)):
        ax3.text(dd + 0.25, yi + 0.17, f"+{dd}", fontsize=7.0, color=SLATE_1, va="center")
        td_lbl = f"+{td} (仅开发涨)" if (zh and yi == 4) else (f"+{td} (Dev-only)" if (not zh and yi == 4) else f"+{td}")
        ax3.text(td + 0.25, yi - 0.17, td_lbl, fontsize=7.0, color=ACCENT_TEAL, fontweight="bold", va="center")

    ax3.set_yticks(y_idx)
    ax3.set_yticklabels(labels_g, fontsize=7.3, color=INK_DARK)
    ax3.invert_yaxis()
    ax3.set_xlim(0, 14.5)
    ax3.set_xlabel("单轮新增通过题数" if zh else "Newly Passed Items in Round", fontsize=7.8, color=INK_DARK)
    clean_axes(ax3, grid_axis="none")
    ax3.legend(loc="lower right", frameon=False, fontsize=8.3)

    save_both(fig, "fig4_fitting_regime", zh)


# ---------------------------------------------------------------------------
# Figure 5: 14 Question Types Split into 3 Separate Side-by-Side Panels by Regime!
#   Panel a: 1. Good Fit (4 types; both Dev and Test >= 50%)
#   Panel b: 2. Surface-Phrasing Overfitting (6 types; Dev >= 50%, steep Test drop)
#   Panel c: 3. Capacity Underfitting (4 types; both Dev and Test <= 40%)
# Zero internal divider lines or floating callout boxes colliding with bars!
# ---------------------------------------------------------------------------
def make_fig5_skill_regimes(zh: bool = False):
    heading, _ = set_font(zh)
    fig = plt.figure(figsize=(12.8, 3.9), dpi=300)

    ax_a = fig.add_axes([0.115, 0.18, 0.205, 0.66])
    ax_b = fig.add_axes([0.445, 0.18, 0.215, 0.66])
    ax_c = fig.add_axes([0.785, 0.18, 0.200, 0.66])

    if zh:
        good_data = [
            ("写通知请假条", 86.7, 100.0),
            ("常识问答",     66.7,  66.7),
            ("多轮追问缺项", 50.0,  62.5),
            ("多轮换语气",   60.0,  50.0),
        ]
        overfit_data = [
            ("格式转换",     93.3,  50.0),
            ("朋友倾诉安慰", 60.0,  33.3),
            ("多轮中途改主意", 50.0, 25.0),
            ("材料信息提取", 53.3,  16.7),
            ("多轮跨轮算总账", 70.0, 12.5),
            ("居家收纳建议", 53.3,   0.0),
        ]
        underfit_data = [
            ("多轮遵守限制", 40.0,  37.5),
            ("单轮算术计算", 20.0,  33.3),
            ("多轮代词指代", 30.0,  12.5),
            ("指出问题不明", 33.3,   0.0),
        ]
        titles = [
            ("a", "1. 新题也稳定（4 类，两边 ≥ 50%）"),
            ("b", "2. 只认练习题的说法（6 类，新题骤降）"),
            ("c", "3. 规则不够用（4 类，两边 ≤ 40%）"),
        ]
    else:
        good_data = [
            ("Write Notice",   86.7, 100.0),
            ("Knowledge QA",   66.7,  66.7),
            ("Multi: Clarify", 50.0,  62.5),
            ("Multi: Rewrite", 60.0,  50.0),
        ]
        overfit_data = [
            ("Format Convert", 93.3,  50.0),
            ("Social Comfort", 60.0,  33.3),
            ("Multi: Revision",50.0,  25.0),
            ("Material Facts", 53.3,  16.7),
            ("Multi: Sum",     70.0,  12.5),
            ("Home Tidying",   53.3,   0.0),
        ]
        underfit_data = [
            ("Multi: Limits",  40.0,  37.5),
            ("Single Math",    20.0,  33.3),
            ("Multi: Pronoun", 30.0,  12.5),
            ("Spot Ambiguity", 33.3,   0.0),
        ]
        titles = [
            ("a", "1. Stable on New Questions (4 Types; Both ≥ 50%)"),
            ("b", "2. Practice-Only Wording (6 Types; Test Drops)"),
            ("c", "3. Rules Not Enough (4 Types; Both ≤ 40%)"),
        ]

    for ax, (plet, ptitle), data in zip((ax_a, ax_b, ax_c), titles, (good_data, overfit_data, underfit_data)):
        ax.text(-0.48, 1.15, plet, transform=ax.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
        ax.text(-0.38, 1.14, ptitle, transform=ax.transAxes, fontproperties=heading, fontsize=8.6, fontweight="bold", color=INK_DARK, ha="left", va="top")

        y = np.arange(len(data))
        names = [d[0] for d in data]
        devs  = [d[1] for d in data]
        tsts  = [d[2] for d in data]

        offset = 0.17
        for yi, (dv, tv) in enumerate(zip(devs, tsts)):
            ax.plot((dv, tv), (yi - offset, yi + offset), color=SLATE_3, lw=1.15, zorder=2)
            ax.annotate(f"{dv:.1f}%", (dv, yi - offset), (4, 3), textcoords="offset points",
                        fontsize=7.4, color=SLATE_1, va="bottom", zorder=4)
            ax.annotate(f"{tv:.1f}%", (tv, yi + offset), (4, -3), textcoords="offset points",
                        fontsize=7.4, fontweight="bold", color=ACCENT_TEAL, va="top", zorder=4)
        ax.scatter(devs, y - offset, marker="s", s=33, color=DATA_BLUE, edgecolor=BG_PAPER,
                   linewidth=0.55, label="开发集" if zh else "Development", zorder=3, clip_on=False)
        ax.scatter(tsts, y + offset, marker="D", s=38, color=ACCENT_TEAL, edgecolor=BG_PAPER,
                   linewidth=0.55, label="测试集" if zh else "Test", zorder=3, clip_on=False)

        ax.set_yticks(y)
        ax.set_yticklabels(names, fontsize=7.6, fontweight="bold", color=INK_DARK)
        ax.set_ylim(len(data) - 0.27, -0.57)
        ax.set_xlim(0, 119)
        ax.set_xticks([0, 50, 100])
        ax.set_xlabel("通过率 (%)" if zh else "Pass Rate (%)", fontsize=7.8, color=INK_DARK)
        clean_axes(ax, grid_axis="x")
        ax.legend(loc="upper left", bbox_to_anchor=(-0.04, 1.09), ncol=2, frameon=False,
                  fontsize=8.3, borderaxespad=0, columnspacing=0.9, handletextpad=0.24)

    save_both(fig, "fig5_skill_regimes", zh)


# ---------------------------------------------------------------------------
# Figure 6: Multi-Turn Half-Pair vs. Full-Pair Drop (a) & Per-Module Net Gains (b)
# Dedicated 2-panel bar figure with generous spacing!
# ---------------------------------------------------------------------------
def make_fig6_pair_and_lanes(zh: bool = False):
    heading, _ = set_font(zh)
    fig = plt.figure(figsize=(12.8, 3.8), dpi=300)

    ax_a = fig.add_axes([0.07, 0.18, 0.38, 0.68])
    ax_b = fig.add_axes([0.58, 0.18, 0.40, 0.68])

    ax_a.text(-0.15, 1.14, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.09, 1.13,
              "多轮同题：至少答对一问与两问全对" if zh
              else "Multi-Turn Pairs: At Least One Side vs Both",
              transform=ax_a.transAxes, fontproperties=heading, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    x_splits = np.arange(3)
    partial_rates = [31/60*100, 9/24*100, 11/24*100]  # 51.7%, 37.5%, 45.8%
    strict_rates  = [29/60*100, 4/24*100,  5/24*100]  # 48.3%, 16.7%, 20.8%

    w_bar = 0.28
    ax_a.bar(x_splits - w_bar/2, partial_rates, width=w_bar, facecolor=to_rgba(DATA_BLUE, 0.24), edgecolor=DATA_BLUE, lw=0.85, label="至少答对一问" if zh else "At least one side")
    ax_a.bar(x_splits + w_bar/2, strict_rates,  width=w_bar, facecolor=to_rgba(ACCENT_TEAL, 0.65), edgecolor=ACCENT_TEAL, lw=0.85, label="两问全对" if zh else "Both sides")

    for xi, (pr, sr) in enumerate(zip(partial_rates, strict_rates)):
        ax_a.text(xi - w_bar/2, pr + 1.5, f"{pr:.1f}%", fontsize=7.5, color=INK_MID, ha="center", va="bottom")
        ax_a.text(xi + w_bar/2, sr + 1.5, f"{sr:.1f}%", fontsize=7.6, fontweight="bold", color=ACCENT_TEAL, ha="center", va="bottom")

    ax_a.annotate("", xy=(2 + w_bar/2, 27.5), xytext=(2 + w_bar/2, 45.8),
                  arrowprops=dict(arrowstyle="->", color=INK_MID, lw=1.0))
    ax_a.text(2 + w_bar/2 + 0.06, 36.5, "−25.0%\n有一面没答对" if zh else "−25.0%\none side missed",
              fontsize=7.2, fontweight="bold", color=INK_DARK, ha="left", va="center")

    ax_a.set_xticks(x_splits)
    ax_a.set_xticklabels(["开发集 (60 对)", "验证集 (24 对)", "测试集 (24 对)"] if zh
                         else ["Development (60 pairs)", "Validation (24 pairs)", "Test (24 pairs)"],
                         fontsize=8.0, fontweight="bold", color=INK_DARK)
    ax_a.set_ylim(0, 66)
    ax_a.set_ylabel("占多轮题组数比例 (%)" if zh else "Share of Multi-Turn Pairs (%)", fontsize=8.0, color=INK_DARK)
    clean_axes(ax_a, grid_axis="y")
    ax_a.legend(loc="upper right", frameon=False, fontsize=8.5)

    # Panel b: 6 Code Modules Net Contribution (recomputed from results/results.tsv)
    gains, kept, dispatched, total_gain = lane_gains_from_ledger()
    lanes_sorted = sorted(gains, key=lambda lane: -gains[lane])
    zh_names = {
        "followup": "追问承接模块",
        "formatting": "格式拟稿模块",
        "reasoning": "算账推理模块",
        "answer_routing": "默认接话模块",
        "dialogue_state": "状态提取模块",
        "knowledge": "常识问答模块",
    }

    ax_b.text(-0.22, 1.14, "b", transform=ax_b.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_b.text(-0.15, 1.13,
              f"6 个模块带来的新增开发集通过题数（共 +{total_gain} 题）" if zh
              else f"Dev Dialogues Added by Module (+{total_gain} Total)",
              transform=ax_b.transAxes, fontproperties=heading, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    my = np.arange(len(lanes_sorted))
    bar_colors = [to_rgba(DATA_BLUE, 0.70), *([to_rgba(DATA_BLUE, 0.38)] * (len(lanes_sorted) - 1))]
    ax_b.barh(my, [gains[lane] for lane in lanes_sorted], height=0.54,
              facecolor=bar_colors, edgecolor=DATA_BLUE, linewidth=0.8)

    for yi, lane in enumerate(lanes_sorted):
        note = (f"+{gains[lane]} 题 · {kept.get(lane, 0)}/{dispatched[lane]} 轮保留" if zh
                else f"+{gains[lane]} items | {kept.get(lane, 0)}/{dispatched[lane]} kept")
        ax_b.text(gains[lane] + 0.8, yi, note,
                  fontsize=7.2, color=INK_DARK, fontweight="bold" if yi == 0 else "normal", va="center")

    ax_b.set_yticks(my)
    ax_b.set_yticklabels([zh_names[lane] if zh else lane for lane in lanes_sorted],
                         fontsize=7.6, fontweight="bold", color=INK_DARK)
    ax_b.invert_yaxis()
    ax_b.set_xlim(0, max(gains.values()) + 14)
    ax_b.set_xlabel("累计新增开发集通过题数" if zh else "Cumulative Dev Dialogues Added", fontsize=8.0, color=INK_DARK)
    clean_axes(ax_b, grid_axis="x")

    save_both(fig, "fig6_pair_and_lanes", zh)


# ---------------------------------------------------------------------------
# Figure 7: Concrete Case Studies (a: Paired Score Comparison, b: R06 vs R09, c: 4-Turn Timeline)
# Cleaned of extra dashed reference lines!
# ---------------------------------------------------------------------------
def make_fig7_cases(zh: bool = False):
    heading, prose = set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.1), dpi=300)

    ax_a = fig.add_axes([0.15, 0.54, 0.33, 0.36])
    ax_a.text(-0.42, 1.18, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.34, 1.17,
              "同题两问的模块打分：例 1 两问全对，例 3 反问没被认出" if zh
              else "Paired Score Comparison: Example 1 (Full Pass) vs. Example 3 (B Misses)",
              transform=ax_a.transAxes, fontproperties=heading, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    y_cases = np.arange(4)
    case_scores = [1.00, 1.00, 1.00, 0.15]
    case_edges = (DATA_BLUE, DATA_BLUE, SLATE_1, SIGNAL_RED)
    if zh:
        case_labels = ["例1-借收音麦（105室）", "例1-借三脚架（203室）", "例3-正问（已确认高速）", "例3-反问（路线未确认）"]
        case_notes  = [
            "1.00 分｜105 室、押金 120 元 [答对]",
            "1.00 分｜203 室、押金 50 元 [答对]",
            "1.00 分｜答：走机场高速每人 22 元 [答对]",
            "0.15 分｜没有追问路线，改用保底接话 [失分]",
        ]
    else:
        case_labels = ["Ex1 - Radio mic (Room 105)", "Ex1 - Tripod (Room 203)", "Ex3 - A (highway confirmed)", "Ex3 - B (route unclear)"]
        case_notes  = [
            "1.00 | Room 105, deposit 120 RMB [Pass]",
            "1.00 | Room 203, deposit 50 RMB [Pass]",
            "1.00 | answers 22 RMB/person via highway [Pass]",
            "0.15 | No route question, fallback [Fail]",
        ]

    ax_a.barh(y_cases, [1.0]*4, height=0.52, color=BG_PANEL, edgecolor="none")
    ax_a.barh(y_cases, case_scores, height=0.52, facecolor=[to_rgba(c, 0.20) for c in case_edges],
              edgecolor=case_edges, linewidth=0.8)

    for yi, (sc, note) in enumerate(zip(case_scores, case_notes)):
        txt_x = 0.03 if sc >= 0.5 else sc + 0.03
        txt_col = INK_DARK if sc >= 0.5 else SIGNAL_RED
        ax_a.text(txt_x, yi, note, fontsize=7.0, fontweight="bold", color=txt_col, ha="left", va="center")

    ax_a.set_yticks(y_cases)
    ax_a.set_yticklabels(case_labels, fontsize=7.5, fontweight="bold", color=INK_DARK)
    ax_a.invert_yaxis()
    ax_a.set_xlim(0, 1.05)
    ax_a.set_xticks([0.0, 0.15, 0.50, 0.85, 1.00])
    ax_a.set_xlabel("触发模块的分数" if zh else "Score of the Triggered Module", fontsize=7.6, color=INK_MID)
    clean_axes(ax_a, grid_axis="none")

    # Panel b (Top-Right): Round 6 Priority Hijack vs Round 9 Fix
    ax_b = fig.add_axes([0.62, 0.54, 0.36, 0.36])
    ax_b.text(-0.22, 1.18, "b", transform=ax_b.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_b.text(-0.15, 1.17,
              "第 6 轮改错 1 道旧题被撤回，第 9 轮修改保留" if zh
              else "Round 6: One Broken Item Reverted; Round 9 Edit Kept",
              transform=ax_b.transAxes, fontproperties=heading, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    x_grp = np.arange(2)
    newly = [5, 5]
    broken = [1, 0]

    wb = 0.28
    ax_b.bar(x_grp - wb/2, newly, width=wb, facecolor=to_rgba(ACCENT_TEAL, 0.24), edgecolor=ACCENT_TEAL, linewidth=0.85)
    ax_b.bar(x_grp[0] + wb/2, broken[0], width=wb, facecolor=to_rgba(SIGNAL_RED, 0.22), edgecolor=SIGNAL_RED, linewidth=0.85)

    ax_b.text(0 - wb/2, 2.5, "新答对" if zh else "newly correct", fontsize=6.8, color=INK_DARK, ha="center", va="center")
    ax_b.text(1 - wb/2, 2.5, "新答对" if zh else "newly correct", fontsize=6.8, color=INK_DARK, ha="center", va="center")
    ax_b.text(0 + wb/2, 0.5, "改错" if zh else "broken", fontsize=6.8, color=INK_DARK, ha="center", va="center")

    for xi, v in zip(x_grp - wb/2, newly):
        ax_b.text(xi, v + 0.15, f"{v}", fontsize=7.4, fontweight="bold", color=ACCENT_TEAL, ha="center", va="bottom")
    ax_b.text(0 + wb/2, 1.15, "1", fontsize=7.4, fontweight="bold", color=SIGNAL_RED, ha="center", va="bottom")
    ax_b.text(1 + wb/2, 0.10, "0", fontsize=7.4, fontweight="bold", color=INK_MUTED, ha="center", va="bottom")

    ax_b.set_xticks(x_grp)
    ax_b.set_xticklabels(["第 6 轮（常识抢答 1 道旧题）\n新答对 5，改错 1 → 撤回", "第 9 轮（个人建议类让位）\n新答对 5，改错 0 → 保留"] if zh
                         else ["Round 6 (knowledge takes over)\n5 new, 1 broken → reverted", "Round 9 (yields on personal advice)\n5 new, 0 broken → kept"],
                         fontsize=7.2, fontweight="bold", color=INK_DARK)
    ax_b.set_xlim(-0.36, 1.36)
    ax_b.set_ylim(0, 6.2)
    ax_b.set_ylabel("题数" if zh else "Items", fontsize=7.6, color=INK_MID)
    clean_axes(ax_b, grid_axis="y")

    # Panel c (Bottom Full Width): 4-Turn Context Accumulation Timeline
    ax_c = fig.add_axes([0.01, 0.02, 0.98, 0.39])
    ax_c.set_xlim(0, 12.8)
    ax_c.set_ylim(0, 2.2)
    ax_c.axis("off")

    ax_c.text(0.05, 2.12, "c", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_c.text(0.32, 2.10,
              "例 2：连续四轮对话（电影、音乐与反问，4/4 通过）" if zh
              else "Example 2: Four-turn dialogue on films and music (4/4 passed)",
              fontproperties=heading, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    if zh:
        turns_data = [
            ("第 1 轮", "用户：「你看过《白夜》吗」", "本轮要点：承认看不了，反问剧情",
             "程序回复：\n「我没法真看剧，不过《白夜》听着挺有故事感，\n讲啥的呀？」"),
            ("第 2 轮", "用户：「你看过什么电影」", "本轮要点：转到电影类型",
             "程序回复：\n「我没法看电影，不过悬疑、科幻都能聊，\n你爱看哪类？」"),
            ("第 3 轮", "用户：「你听过什么音乐」", "本轮要点：转到音乐类型",
             "程序回复：\n「我没法真听歌，不过流行和纯音乐都能聊，\n你在听哪首？」"),
            ("第 4 轮", "用户：「《夜之向日葵》」", "本轮要点：接住歌名，反问类型",
             "程序回复：\n「《夜之向日葵》这名字好温暖好听，\n是纯音乐还是歌呀？」"),
        ]
    else:
        turns_data = [
            ("Turn 1", "User: 'Have you seen White Night?'", "Point: admit limits, ask about plot",
             "Bot:\n'I can't watch shows;\nwhat is White Night about?'"),
            ("Turn 2", "User: 'What films have you seen?'", "Point: move to film genres",
             "Bot:\n'I can't watch films, but mystery or sci-fi?'"),
            ("Turn 3", "User: 'What music have you heard?'", "Point: move to music genres",
             "Bot:\n'I can't listen, but pop or instrumental?\nWhat's on?'"),
            ("Turn 4", "User: 'Sunflower of the Night.'", "Point: pick up the title, ask the genre",
             "Bot:\n'Sounds warm. Instrumental or a song?'"),
        ]

    for idx, (t_hdr, u_txt, slot_txt, b_txt) in enumerate(turns_data):
        tx = 0.08 + idx * 3.18
        tw = 2.98
        is_last = idx == len(turns_data) - 1
        draw_card(ax_c, tx, 0.08, tw, 1.74, CARD_PAPER, radius=0.16)
        draw_card(ax_c, tx + tw - 0.68, 1.53, 0.54, 0.23, CARD_SAGE,
                  radius=0.10, edge="none", zorder=3)
        ax_c.text(tx + 0.14, 1.65, t_hdr, fontsize=9.0, fontweight="bold", color=SLATE_1,
                  ha="left", va="center", zorder=4)
        ax_c.text(tx + tw - 0.41, 1.65, "通过" if zh else "pass", fontsize=7.4, color=ACCENT_TEAL,
                  ha="center", va="center", zorder=4)
        draw_card(ax_c, tx + 0.10, 1.11, tw - 0.20, 0.32, CARD_INPUT,
                  radius=0.11, edge="none", zorder=3)
        ax_c.text(tx + 0.19, 1.27, u_txt, fontproperties=prose, fontsize=8.3, color=INK_DARK,
                  ha="left", va="center", zorder=4)
        ax_c.text(tx + 0.17, 0.93, slot_txt, fontsize=7.7, color=INK_MID,
                  ha="left", va="center", zorder=4)
        draw_card(ax_c, tx + 0.10, 0.18, tw - 0.20, 0.60, CARD_SAGE if is_last else BG_PAPER,
                  radius=0.12, edge="none", zorder=3)
        ax_c.text(tx + 0.19, 0.69, b_txt, fontproperties=prose, fontsize=8.0, color=INK_DARK,
                  ha="left", va="top", linespacing=1.23, zorder=4)

        if idx < 3:
            ax_c.annotate("", xy=(tx + tw + 0.18, 0.95), xytext=(tx + tw + 0.02, 0.95),
                          arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.18", lw=1.0, color=SLATE_1))

    save_both(fig, "fig7_cases", zh)


if __name__ == "__main__":
    verify_palette_w3c()
    for zh_flag in (False, True):
        make_fig0_motivation(zh_flag)
        make_fig1_overview(zh_flag)
        make_fig2_dataset(zh_flag)
        make_fig3_trajectory(zh_flag)
        make_fig4_fitting_regime(zh_flag)
        make_fig5_skill_regimes(zh_flag)
        make_fig6_pair_and_lanes(zh_flag)
        make_fig7_cases(zh_flag)
    print("Generated all 8 figures in both languages.")
