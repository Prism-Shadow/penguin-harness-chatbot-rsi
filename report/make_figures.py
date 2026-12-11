import csv
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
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


# --- 60% Layer: Paper, Quiet Surfaces, Hairlines & Typography ---
BG_PAPER    = "#FFFFFF"
BG_PANEL    = oklch_to_hex(0.976, 0.004, 248)  # #F5F7FA quiet zone fill
BG_SUBTLE   = oklch_to_hex(0.955, 0.007, 248)  # #EDF1F6 subtle header/band
RULE_GRID   = oklch_to_hex(0.925, 0.006, 248)  # ultra-subtle hairline grid
RULE_BORDER = oklch_to_hex(0.810, 0.012, 248)  # #BEC6D2 clean structural stroke
INK_DARK    = oklch_to_hex(0.240, 0.015, 248)  # #1B212C primary ink (16.1:1 on white)
INK_MID     = oklch_to_hex(0.440, 0.015, 248)  # #4E5664 secondary text (7.3:1 on white)
INK_MUTED   = oklch_to_hex(0.550, 0.012, 248)  # #6E7683 ticks & notes (4.6:1 on white)

# --- 30% Layer: Cohesive Slate-Blue Structural Ramp (same hue H=248, stepped L) ---
SLATE_1     = oklch_to_hex(0.410, 0.095, 248)  # Deep Slate Navy (Dev series / primary structure, 8.8:1)
SLATE_2     = oklch_to_hex(0.550, 0.082, 248)  # Mid Slate Blue (Val series / secondary bar, 4.7:1)
SLATE_3     = oklch_to_hex(0.710, 0.055, 248)  # Soft Slate Blue (Tertiary stack / context bar)
SLATE_4     = oklch_to_hex(0.885, 0.024, 248)  # Pale Slate Wash (Track background / inactive slot)

# --- 10% Layer: Focal Accent (Test Generalization) & Sparse Proofreader Red ---
ACCENT_TEAL = oklch_to_hex(0.500, 0.105, 184)  # Deep Verdigris Teal (Test set focal signal, 5.5:1)
TEAL_PALE   = oklch_to_hex(0.935, 0.025, 184)  # Soft mint highlight wash
SIGNAL_RED  = oklch_to_hex(0.485, 0.142, 26)   # Proofreader Red (R06 revert / overfitting signal, 6.2:1)
RED_PALE    = oklch_to_hex(0.945, 0.022, 26)   # Soft rose highlight wash


def verify_palette_w3c():
    checks = [
        ("INK_DARK on BG_PAPER", INK_DARK, BG_PAPER, 12.0),
        ("INK_MID on BG_PAPER", INK_MID, BG_PAPER, 6.0),
        ("INK_MUTED on BG_PAPER", INK_MUTED, BG_PAPER, 4.5),
        ("SLATE_1 on BG_PAPER", SLATE_1, BG_PAPER, 7.0),
        ("ACCENT_TEAL on BG_PAPER", ACCENT_TEAL, BG_PAPER, 4.5),
        ("SIGNAL_RED on BG_PAPER", SIGNAL_RED, BG_PAPER, 4.5),
    ]
    for label, fg, bg, min_ratio in checks:
        ratio = w3c_contrast(fg, bg)
        assert ratio >= min_ratio, f"W3C contrast failed for {label}: {ratio:.2f} < {min_ratio}"


def set_font(zh: bool):
    if zh:
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial", "DejaVu Sans"]
    else:
        plt.rcParams["font.sans-serif"] = ["Arial", "Microsoft YaHei", "DejaVu Sans"]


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
    fig.savefig(FIG_DIR / f"{stem}{suffix}.svg", bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Figure 0: Motivation teaser — a multi-turn dialogue and the runtime target
# ---------------------------------------------------------------------------
def make_fig0_motivation(zh: bool = False):
    """Motivation: the observed version-to-version trajectory of the self-iteration loop."""
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.6), dpi=300)

    idx = np.arange(len(TRAJ))
    dev = np.array([r["dev_passed"] / 240.0 * 100 for r in TRAJ])
    tst = np.array([r["test_passed"] / 96.0 * 100 for r in TRAJ])

    # ---------------- Panel a: pass-rate trajectory ----------------
    ax = fig.add_axes([0.065, 0.40, 0.885, 0.50])
    ax.text(-0.085, 1.10, "a", transform=ax.transAxes, fontsize=12,
            fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax.text(-0.055, 1.09,
            "通过率随版本变化" if zh else "Pass rate across versions",
            transform=ax.transAxes, fontsize=10.4, fontweight="bold",
            color=INK_DARK, ha="left", va="top")

    ax.axvspan(21, 34.5, color=RED_PALE, alpha=0.30, zorder=0)
    ax.axvline(21, color=RULE_BORDER, lw=0.8, ls="--", zorder=1)
    ax.plot(idx, dev, color=SLATE_1, lw=2.0, zorder=4)
    ax.plot(idx, tst, color=ACCENT_TEAL, lw=2.3, zorder=5)

    ax.scatter([0], [dev[0]], color=SLATE_1, s=22, zorder=6)
    ax.scatter([0], [tst[0]], color=ACCENT_TEAL, s=22, zorder=6)
    ax.scatter([5], [dev[5]], color=SIGNAL_RED, s=30, marker="x", lw=1.5, zorder=7)
    ax.scatter([34], [dev[34]], color=SLATE_1, s=26, zorder=6)
    ax.scatter([34], [tst[34]], color=ACCENT_TEAL, s=26, zorder=6)

    ann06 = ("第 6 轮：改错 1 道旧题\n整轮撤回" if zh
             else "Round 6: one old item broken\nedit reverted")
    ax.annotate(ann06, xy=(5, dev[5]), xytext=(6.2, 26),
                fontsize=7.6, fontweight="bold", color=SIGNAL_RED,
                ha="left", va="center",
                arrowprops=dict(arrowstyle="->", color=SIGNAL_RED, lw=0.85))

    ax.text(33.2, dev[-1] + 2.2,
            "开发 54.2%\n(130/240)" if zh else "Dev 54.2%\n(130/240)",
            fontsize=7.4, fontweight="bold", color=SLATE_1,
            ha="right", va="bottom")
    ax.text(33.2, tst[-1] - 7.5,
            "测试 35.4%\n(34/96)" if zh else "Test 35.4%\n(34/96)",
            fontsize=7.4, fontweight="bold", color=ACCENT_TEAL,
            ha="right", va="top")

    ax.annotate("", xy=(34.9, dev[-1]), xytext=(34.9, tst[-1]),
                arrowprops=dict(arrowstyle="<->", color=SIGNAL_RED, lw=0.9))
    ax.text(35.15, (dev[-1] + tst[-1]) / 2, "18.8%", rotation=90,
            fontsize=7.2, fontweight="bold", color=SIGNAL_RED,
            ha="left", va="center")

    ax.set_xlim(-0.8, 36.2)
    ax.set_ylim(-2, 62)
    ax.set_xticks([0, 5, 21, 34])
    ax.set_xticklabels(["B0", "R06*", "R22", "R35"], fontsize=8.0)
    ax.set_ylabel("通过率 (%)" if zh else "Pass rate (%)", fontsize=8.2, color=INK_DARK)
    clean_axes(ax, grid_axis="y")
    ax.spines["bottom"].set_bounds(0, 34)
    ax.spines["left"].set_bounds(0, 60)

    h_dev, = ax.plot([], [], color=SLATE_1, lw=2.0)
    h_tst, = ax.plot([], [], color=ACCENT_TEAL, lw=2.3)
    ax.legend([h_dev, h_tst], ["开发集" if zh else "Development", "测试集" if zh else "Test"],
              loc="upper left", bbox_to_anchor=(0.01, 0.99), frameon=False, fontsize=7.6)

    # ---------------- Panel b: decision strip ----------------
    axb = fig.add_axes([0.065, 0.07, 0.885, 0.22])
    axb.set_xlim(-0.8, 36.2)
    axb.set_ylim(0, 1.0)
    axb.axis("off")

    axb.text(-0.055, 0.96,
             "每一轮的决定（34 轮，B0 为起点）" if zh else "Decision per round (34 rounds; B0 is the start)",
             transform=axb.transAxes, fontsize=10.0, fontweight="bold",
             color=INK_DARK, ha="left", va="top")

    color_map = {
        "baseline": SLATE_3,
        "accepted": ACCENT_TEAL,
        "regression": SIGNAL_RED,
        "invalid": INK_MUTED,
    }
    for i, row in enumerate(TRAJ):
        c = color_map.get(row["decision"], INK_MUTED)
        axb.add_patch(mpatches.Rectangle((i - 0.32, 0.38), 0.64, 0.30,
                                         facecolor=c, edgecolor="#FFFFFF", lw=0.55))

    # legend on the right
    items = [("保留 32" if zh else "Kept 32", ACCENT_TEAL),
             ("撤回 1" if zh else "Reverted 1", SIGNAL_RED),
             ("未提交 1" if zh else "Not submitted 1", INK_MUTED)]
    lx = 24.2
    for lab, c in items:
        axb.add_patch(mpatches.Rectangle((lx, 0.79), 0.55, 0.15,
                                         facecolor=c, edgecolor="none"))
        axb.text(lx + 0.72, 0.865, lab, fontsize=7.2, color=INK_MID,
                 ha="left", va="center")
        lx += 3.8

    save_both(fig, "fig0_motivation", zh)


# ---------------------------------------------------------------------------
# Figure 1: Visual System Pipeline (a), Turn-Slice Filter (b), & 5-Tier Score Competition (c)
# Minimal connector lines: no orthogonal multi-segment branches or diagonal fan-lines.
# ---------------------------------------------------------------------------
def make_fig1_overview(zh: bool = False):
    """Method block diagram: (a) multi-agent development loop; (b) evolved bot runtime."""
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.7), dpi=300)

    # ======================= (a) Development loop =======================
    ax = fig.add_axes([0.005, 0.53, 0.99, 0.46])
    ax.set_xlim(0, 12.8)
    ax.set_ylim(0, 3.3)
    ax.axis("off")

    ax.text(0.05, 3.26, "a", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax.text(0.32, 3.24,
            "多 Agent 自动改代码流程" if zh else "Multi-agent coding loop",
            fontsize=9.4, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax.text(12.74, 3.24,
            "34 轮 · 260 次请求 · 32/34 轮保留" if zh else "34 rounds · 260 requests · 32/34 kept",
            fontsize=7.6, color=INK_MUTED, ha="right", va="top")

    def card(x, y, w, h, title, lines, edge=SLATE_2, face=BG_PAPER, lw=0.9, tcol=SLATE_1):
        ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h,
                     boxstyle="round,pad=0.015,rounding_size=0.05",
                     facecolor=face, edgecolor=edge, lw=lw, zorder=2))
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
          "只交给对应模块" if zh else "Only the owning module"])

    # Step 3: six agents
    ax.add_patch(mpatches.FancyBboxPatch((4.62, 1.52), 3.86, 1.14,
                 boxstyle="round,pad=0.015,rounding_size=0.05",
                 facecolor=BG_PANEL, edgecolor=RULE_BORDER, lw=0.85, zorder=1))
    ax.text(4.76, 2.55,
            "6 个编码 Agent（各改自己的模块目录）" if zh else "6 coding agents (each owns its module folder)",
            fontsize=8.1, fontweight="bold", color=SLATE_1, ha="left", va="top", zorder=4)
    ax.text(4.76, 2.39,
            "4 个任务同时进行 · 每任务 8 次请求 · 每轮重跑全部开发题" if zh
            else "4 tasks at once · 8 requests each · full dev rerun",
            fontsize=6.5, color=INK_MID, ha="left", va="top", zorder=4)

    lanes = (["状态提取", "默认接话", "追问承接", "常识问答", "算账推理", "格式拟稿"] if zh
             else ["dialogue_state", "answer_routing", "followup", "knowledge", "reasoning", "formatting"])
    for i, lane in enumerate(lanes):
        cx = 4.76 + (i % 3) * 1.22
        cy = 2.00 if i < 3 else 1.64
        ax.add_patch(mpatches.FancyBboxPatch((cx, cy), 1.14, 0.28,
                     boxstyle="round,pad=0.01,rounding_size=0.04",
                     facecolor=BG_PAPER, edgecolor=SLATE_3, lw=0.7, zorder=3))
        ax.text(cx + 0.57, cy + 0.14, lane, fontsize=7.4 if zh else 6.1,
                color=INK_DARK, ha="center", va="center", zorder=4)

    # Step 4: gate
    card(8.68, 1.72, 1.50, 0.92,
         "自检 + 防退步检查" if zh else "Checks before keeping",
         ["重跑全部开发题" if zh else "Rerun every dev item",
          "旧题变错即撤回" if zh else "Any old break reverts"])
    ax.text(9.43, 1.84,
            "保留 32 · 退回 1" if zh else "kept 32 · reverted 1",
            fontsize=6.5, color=INK_MUTED, ha="center", va="center", zorder=4)

    arrow(2.24, 2.18, 2.40, 2.18)
    arrow(4.44, 2.18, 4.60, 2.18)
    arrow(8.50, 2.18, 8.66, 2.18)

    # Kept path with milestone scores
    ax.add_patch(mpatches.FancyBboxPatch((0.12, 0.32), 10.06, 0.82,
                 boxstyle="round,pad=0.015,rounding_size=0.05",
                 facecolor=BG_PAPER, edgecolor=RULE_BORDER, lw=0.8, zorder=1))
    ax.text(0.26, 1.04,
            "版本推进：B0 → R35（开发集整题通过数）" if zh
            else "Kept path B0 → R35 (dev dialogues passed)",
            fontsize=7.3, fontweight="bold", color=SLATE_1, ha="left", va="top", zorder=4)
    milestones = [("B0", "0/240", SLATE_4, INK_MID), ("R04", "16/240", SLATE_3, INK_DARK),
                  ("R13", "51/240", SLATE_2, "#FFFFFF"), ("R22", "80/240", SLATE_1, "#FFFFFF"),
                  ("R35", "130/240", ACCENT_TEAL, "#FFFFFF")]
    for i, (lbl, score, bg, fg) in enumerate(milestones):
        mx = 0.30 + i * 1.96
        ax.add_patch(mpatches.FancyBboxPatch((mx, 0.46), 1.80, 0.32,
                     boxstyle="round,pad=0.01,rounding_size=0.04",
                     facecolor=bg, edgecolor="none", zorder=3))
        ax.text(mx + 0.90, 0.62, f"{lbl} ({score})", fontsize=6.9, fontweight="bold",
                color=fg, ha="center", va="center", zorder=4)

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
                 edgecolor=RULE_BORDER, lw=0.8, ls=(0, (3, 3)), zorder=1))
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
         edge=ACCENT_TEAL, face=TEAL_PALE, lw=1.1, tcol=ACCENT_TEAL)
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
             fontsize=9.4, fontweight="bold", color=INK_DARK, ha="left", va="top")
    axb.text(12.74, 2.32,
             "26 个文件 · 2,612 行 · 无模型、无网络" if zh
             else "26 files · 2,612 lines · no model, no network",
             fontsize=7.6, color=INK_MUTED, ha="right", va="top")

    def bcard(x, y, w, h, title, lines, edge=SLATE_2, face=BG_PAPER, lw=0.9, tcol=SLATE_1):
        axb.add_patch(mpatches.FancyBboxPatch((x, y), w, h,
                      boxstyle="round,pad=0.015,rounding_size=0.05",
                      facecolor=face, edgecolor=edge, lw=lw, zorder=2))
        axb.text(x + 0.14, y + h - 0.13, title, fontsize=8.0, fontweight="bold",
                 color=tcol, ha="left", va="top", zorder=4)
        for i, line in enumerate(lines):
            axb.text(x + 0.14, y + h - 0.39 - i * 0.21, line, fontsize=6.7,
                     color=INK_MID, ha="left", va="top", zorder=4)

    bcard(0.12, 0.78, 1.72, 0.86,
          "对话历史" if zh else "Dialogue history",
          ["用户与程序交替发言" if zh else "Alternating user/bot turns",
           "每轮追加一句" if zh else "Appended each round"])

    bcard(2.06, 0.78, 2.56, 0.86,
          "1 状态提取 bot/memory.py" if zh else "1 State extraction (memory.py)",
          ["只读用户发言，跳过旧回复" if zh else "User turns only, skip old replies",
           "金额、门槛、限制、最新改动" if zh else "Amounts, limits, latest revisions"])

    axb.add_patch(mpatches.FancyBboxPatch((4.90, 0.62), 5.20, 1.16,
                  boxstyle="round,pad=0.015,rounding_size=0.05",
                  facecolor=BG_PANEL, edgecolor=RULE_BORDER, lw=0.85, zorder=1))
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
        axb.add_patch(mpatches.FancyBboxPatch((mx, 1.02), 0.92, 0.30,
                      boxstyle="round,pad=0.01,rounding_size=0.04",
                      facecolor=BG_PAPER, edgecolor=SLATE_3, lw=0.7, zorder=3))
        axb.text(mx + 0.46, 1.17, mod, fontsize=7.1 if zh else 5.9,
                 color=INK_DARK, ha="center", va="center", zorder=4)

    bcard(10.38, 0.78, 2.34, 0.86,
          "3 主入口 bot/bot.py" if zh else "3 Entry bot/bot.py",
          ["取最高分作为回复" if zh else "Highest score becomes the reply",
           "无命中则 0.15 分保底" if zh else "0.15 fallback if none"])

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
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.7), dpi=300)

    ax_a = fig.add_axes([0.08, 0.52, 0.40, 0.38])
    ax_a.text(-0.20, 1.18, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.14, 1.17,
              "三套题库的真实题量规模与三类题型构成（共 432 题）" if zh
              else "True-Scale Split Sizes & 3-Category Proportions (432 Dialogues)",
              transform=ax_a.transAxes, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    splits_y = np.arange(3)
    m_counts = np.array([120, 48, 48])
    o_counts = np.array([75, 30, 30])
    e_counts = np.array([45, 18, 18])

    l1 = "多轮对话 (50%)" if zh else "Multi-Turn (50%)"
    l2 = "单轮客观 (31.25%)" if zh else "Objective (31.25%)"
    l3 = "日常交流 (18.75%)" if zh else "Everyday (18.75%)"

    ax_a.barh(splits_y, m_counts, height=0.52, color=SLATE_1, edgecolor="#FFFFFF", lw=0.8, label=l1)
    ax_a.barh(splits_y, o_counts, left=m_counts, height=0.52, color=SLATE_2, edgecolor="#FFFFFF", lw=0.8, label=l2)
    ax_a.barh(splits_y, e_counts, left=m_counts + o_counts, height=0.52, color=SLATE_3, edgecolor="#FFFFFF", lw=0.8, label=l3)

    for i, (mc, oc, ec) in enumerate(zip(m_counts, o_counts, e_counts)):
        tot = mc + oc + ec
        kps = [388, 149, 146][i]
        ax_a.text(mc / 2, i, f"{mc}", fontsize=7.5, fontweight="bold", color="#FFFFFF", ha="center", va="center")
        ax_a.text(mc + oc / 2, i, f"{oc}", fontsize=7.5, fontweight="bold", color="#FFFFFF", ha="center", va="center")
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
    ax_a.legend(loc="lower right", frameon=False, fontsize=7.3)

    ax_a2 = fig.add_axes([0.01, 0.04, 0.47, 0.36])
    ax_a2.set_xlim(0, 6.0)
    ax_a2.set_ylim(0, 2.1)
    ax_a2.axis("off")

    hdr_a2 = "14 类细分题目的题量分布（开发集 / 验证集 / 测试集每类题数完全同比例）：" if zh else "Exact Item Counts Across All 14 Question Types (Dev / Val / Test):"
    ax_a2.text(0.05, 1.92, hdr_a2, fontsize=7.8, fontweight="bold", color=INK_DARK, ha="left", va="center")

    if zh:
        groups_a2 = [
            (SLATE_1, "多轮对话（6 类正反两问题）", "每类：开发 20 题(10对)｜验证 8 题(4对)｜测试 8 题(4对)",
             "追问缺失条件 · 代词指代 · 遵守限制 · 跨轮算总账 · 中途改主意 · 换语气改写"),
            (SLATE_2, "单轮客观（5 类事实与规则题）", "每类：开发 15 题｜验证 6 题｜测试 6 题",
             "材料信息提取 · 单轮算术 · 格式转换 · 生活与科学常识 · 指出问题哪里不明"),
            (SLATE_3, "日常交流（3 类开放题 + 四轮测试）", "每类：开发 15 题｜验证 6 题｜测试 6 题（另含 45 个连续四轮测试）",
             "朋友倾诉安慰 · 居家收纳建议 · 写通知与请假条"),
        ]
    else:
        groups_a2 = [
            (SLATE_1, "Multi-Turn (6 Paired A/B Types)", "Per type: 20 Dev (10 pairs) | 8 Val (4 pairs) | 8 Test (4 pairs)",
             "Ask missing info · Pronouns · Constraints · Multi-turn sum · Change mind · Tone rewrite"),
            (SLATE_2, "Objective (5 Factual/Rule Types)", "Per type: 15 Dev | 6 Val | 6 Test",
             "Extract facts · Single math · Format conversion · General knowledge · Spot ambiguity"),
            (SLATE_3, "Everyday (3 Open Types + Live)", "Per type: 15 Dev | 6 Val | 6 Test (+45 4-turn live checks)",
             "Comforting a friend · Home tidying tips · Write notice / leave note"),
        ]

    for idx, (col, g_name, g_cnt, g_items) in enumerate(groups_a2):
        gy = 1.48 - idx * 0.56
        ax_a2.add_patch(mpatches.Rectangle((0.05, gy - 0.16), 0.10, 0.38, facecolor=col, edgecolor="none"))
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
              fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    stem_box = mpatches.FancyBboxPatch((0.05, 2.55), 2.15, 1.25, boxstyle="round,pad=0.02,rounding_size=0.05",
                                       facecolor=BG_PANEL, edgecolor=RULE_BORDER, lw=0.85)
    ax_b.add_patch(stem_box)
    if zh:
        ax_b.text(1.12, 3.60, "相同的对话前半段", fontsize=7.8, fontweight="bold", color=INK_DARK, ha="center", va="center")
        ax_b.text(0.16, 3.12, "用户：「满 150 减 30，\n        先买 128 元猫粮」\n程序：「还差 22 元满 150。」",
                  fontsize=7.2, color=INK_MID, ha="left", va="center", linespacing=1.35)
    else:
        ax_b.text(1.12, 3.60, "Shared Dialogue Stem", fontsize=7.8, fontweight="bold", color=INK_DARK, ha="center", va="center")
        ax_b.text(0.16, 3.12, "User: 'Spend 150 save 30;\n       first item 128 RMB'\nBot:  '22 RMB short of 150.'",
                  fontsize=7.2, color=INK_MID, ha="left", va="center", linespacing=1.35)

    box_a = mpatches.FancyBboxPatch((2.65, 3.25), 3.45, 0.72, boxstyle="round,pad=0.02,rounding_size=0.04",
                                    facecolor=BG_PAPER, edgecolor=SLATE_1, lw=0.9)
    box_b = mpatches.FancyBboxPatch((2.65, 2.35), 3.45, 0.72, boxstyle="round,pad=0.02,rounding_size=0.04",
                                    facecolor=BG_PAPER, edgecolor=ACCENT_TEAL, lw=0.9)
    ax_b.add_patch(box_a); ax_b.add_patch(box_b)

    ax_b.annotate("", xy=(2.63, 3.61), xytext=(2.22, 3.30),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.22", lw=0.95, color=SLATE_1))
    ax_b.annotate("", xy=(2.63, 2.71), xytext=(2.22, 3.02),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.22", lw=0.95, color=ACCENT_TEAL))

    if zh:
        ax_b.text(2.78, 3.77, "正问（凑够满减）：「再加 32 元猫砂，实付？」", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 3.45, "必须答出 130 元   ｜   不能出现 160 元、未达", fontsize=7.1, color=INK_MID, ha="left", va="center")
        ax_b.text(2.78, 2.87, "反问（未达满减）：「再加 18 元逗猫棒，实付？」", fontsize=7.5, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
        ax_b.text(2.78, 2.55, "必须答出 146 元   ｜   不能出现 116 元、满减后", fontsize=7.1, color=INK_MID, ha="left", va="center")
    else:
        ax_b.text(2.78, 3.77, "Question A (Meets 150): 'Add 32 RMB litter; net pay?'", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 3.45, "[Must hit] 130 RMB   |   [Forbidden] 160 RMB, short", fontsize=7.1, color=INK_MID, ha="left", va="center")
        ax_b.text(2.78, 2.87, "Question B (Below 150): 'Add 18 RMB toy; net pay?'", fontsize=7.5, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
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
            ("1. 只背单边答案（固定答 130 元）", "通过 (答对)", "失分 (算错)", "0 分（只对一问）", SIGNAL_RED, BG_PAPER),
            ("2. 堆砌正反两词（写 130 或 146 元）", "否决 (含禁词)", "否决 (含禁词)", "0 分（双边否决）", SIGNAL_RED, BG_PANEL),
            ("3. 提取数字并判断满减门槛", "通过 (130元)", "通过 (146元)", "1 分（两问全对）", ACCENT_TEAL, TEAL_PALE),
        ]
    else:
        m_rows = [
            ("1. Memorize one side (always '130')", "Pass (Hit)", "Fail (Wrong)", "0 pt (Half-pair)", SIGNAL_RED, BG_PAPER),
            ("2. Stuff both ('130 or 146 RMB')", "Vetoed (Forbidden)", "Vetoed (Forbidden)", "0 pt (Both vetoed)", SIGNAL_RED, BG_PANEL),
            ("3. Parse numbers & threshold rule", "Pass (130 RMB)", "Pass (146 RMB)", "1 pt (Full pair)", ACCENT_TEAL, TEAL_PALE),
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
                  color=ACCENT_TEAL if ok_a else SIGNAL_RED, ha="left", va="center")
        ax_b.text(mx_cols[2] + 0.08, y_bot + 0.22, r_b, fontsize=7.0, fontweight="bold" if ok_b else "normal",
                  color=ACCENT_TEAL if ok_b else SIGNAL_RED, ha="left", va="center")
        ax_b.text(mx_cols[3] + 0.08, y_bot + 0.22, r_pair, fontsize=7.2, fontweight="bold", color=r_col, ha="left", va="center")

    save_both(fig, "fig2_dataset", zh)


# ---------------------------------------------------------------------------
# Figure 3: Clean 2-Panel Trajectory (Separated so each plot has ONLY 3 solid lines!)
#   Panel a: Dialogue Pass Rate across Development, Validation, and Test (3 solid lines)
#   Panel b: Keypoint Hit Rate across Development, Validation, and Test (3 solid lines)
# ---------------------------------------------------------------------------
def make_fig3_trajectory(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.3), dpi=300)

    ax1 = fig.add_axes([0.055, 0.16, 0.415, 0.72])
    ax2 = fig.add_axes([0.555, 0.16, 0.415, 0.72])

    ax1.text(-0.12, 1.12, "a", transform=ax1.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax1.text(-0.06, 1.11,
             "整题通过率曲线（开发集 / 验证集 / 测试集）" if zh
             else "Dialogue Pass Rate (Development / Validation / Test)",
             transform=ax1.transAxes, fontsize=9.2, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax2.text(-0.12, 1.12, "b", transform=ax2.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax2.text(-0.06, 1.11,
             "得分点命中率曲线（开发集 / 验证集 / 测试集）" if zh
             else "Scoring-Point Hit Rate (Development / Validation / Test)",
             transform=ax2.transAxes, fontsize=9.2, fontweight="bold", color=INK_DARK, ha="left", va="top")

    reqs     = np.array([r["cum_requests"] for r in TRAJ])
    dev_pass = np.array([r["dev_passed"] / 240.0 * 100 for r in TRAJ])
    val_pass = np.array([r["val_passed"] / 96.0 * 100 for r in TRAJ])
    tst_pass = np.array([r["test_passed"] / 96.0 * 100 for r in TRAJ])

    dev_kp   = np.array([r["dev_keypoints"] / 388.0 * 100 for r in TRAJ])
    val_kp   = np.array([r["val_keypoints"] / 149.0 * 100 for r in TRAJ])
    tst_kp   = np.array([r["test_keypoints"] / 146.0 * 100 for r in TRAJ])

    # ---- Panel a: ONLY 3 solid lines (Dev Pass, Test Pass, Val Pass) ----
    ax1.axvspan(157, 260, color=RED_PALE, alpha=0.35, zorder=0)
    ax1.axvline(157, color=RULE_BORDER, lw=0.9, ls="--", zorder=1)
    ax1.text(155, 58.5, "R22（157 次请求）\n之后差距扩大" if zh else "R22 (157 reqs)\ngap widens after",
             fontsize=6.8, fontweight="bold", color=INK_MID, ha="right", va="top")

    ax1.plot(reqs, dev_pass, color=SLATE_1,     lw=2.2, marker="o", markersize=3.0, markevery=4, zorder=4)
    ax1.plot(reqs, tst_pass, color=ACCENT_TEAL, lw=2.4, marker="D", markersize=3.4, markevery=4, zorder=5)
    ax1.plot(reqs, val_pass, color=SLATE_3,     lw=1.7, marker="s", markersize=2.6, markevery=4, zorder=3)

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

    end_x = reqs[-1] + 4
    if zh:
        ax1.text(end_x, dev_pass[-1], "开发集 54.2%\n(130/240)", fontsize=7.3, fontweight="bold", color=SLATE_1, va="center")
        ax1.text(end_x, tst_pass[-1] + 2.2, "测试集 35.4%\n(34/96)", fontsize=7.3, fontweight="bold", color=ACCENT_TEAL, va="center")
        ax1.text(end_x, val_pass[-1] - 2.6, "验证集 32.3%\n(31/96)", fontsize=7.1, color=INK_MID, va="center")
    else:
        ax1.text(end_x, dev_pass[-1], "Dev 54.2%\n(130/240)", fontsize=7.3, fontweight="bold", color=SLATE_1, va="center")
        ax1.text(end_x, tst_pass[-1] + 2.2, "Test 35.4%\n(34/96)", fontsize=7.3, fontweight="bold", color=ACCENT_TEAL, va="center")
        ax1.text(end_x, val_pass[-1] - 2.6, "Val 32.3%\n(31/96)", fontsize=7.1, color=INK_MID, va="center")

    ax1.set_xlim(-5, 325)
    ax1.set_ylim(-2, 62)
    ax1.set_xticks([0, 50, 100, 157, 200, 260])
    ax1.set_xticklabels(["0\n(B0)", "50\n(R08)", "100\n(R14)", "157\n(R22)", "200\n(R28)", "260\n(R35)"], fontsize=7.5)
    ax1.set_xlabel("累计调用大模型请求次数（对应轮次）" if zh else "Cumulative Model Requests (with round)", fontsize=8.0, color=INK_DARK)
    ax1.set_ylabel("整题通过率 (%)" if zh else "Dialogue Pass Rate (%)", fontsize=8.2, color=INK_DARK)
    clean_axes(ax1, grid_axis="y")
    ax1.spines["bottom"].set_bounds(0, 260)
    ax1.spines["left"].set_bounds(0, 60)

    # ---- Panel b: ONLY 3 solid lines (Dev Keypoints, Test Keypoints, Val Keypoints) ----
    ax2.axvspan(157, 260, color=RED_PALE, alpha=0.35, zorder=0)
    ax2.axvline(157, color=RULE_BORDER, lw=0.9, ls="--", zorder=1)
    ax2.text(155, 64.5, "R22（157 次请求）\n得分点差距 0.8% → 12.2%" if zh else "R22 (157 reqs)\nscore-point gap 0.8% → 12.2%",
             fontsize=6.8, fontweight="bold", color=INK_MID, ha="right", va="top")

    ax2.plot(reqs, dev_kp, color=SLATE_1,     lw=2.2, marker="o", markersize=3.0, markevery=4, zorder=4)
    ax2.plot(reqs, tst_kp, color=ACCENT_TEAL, lw=2.4, marker="D", markersize=3.4, markevery=4, zorder=5)
    ax2.plot(reqs, val_kp, color=SLATE_3,     lw=1.7, marker="s", markersize=2.6, markevery=4, zorder=3)

    if zh:
        ax2.text(end_x, dev_kp[-1], "开发得分点 60.1%\n(233/388)", fontsize=7.3, fontweight="bold", color=SLATE_1, va="center")
        ax2.text(end_x, tst_kp[-1] + 2.2, "测试得分点 47.9%\n(70/146)", fontsize=7.3, fontweight="bold", color=ACCENT_TEAL, va="center")
        ax2.text(end_x, val_kp[-1] - 2.6, "验证得分点 43.6%\n(65/149)", fontsize=7.1, color=INK_MID, va="center")
    else:
        ax2.text(end_x, dev_kp[-1], "Dev points 60.1%\n(233/388)", fontsize=7.3, fontweight="bold", color=SLATE_1, va="center")
        ax2.text(end_x, tst_kp[-1] + 2.2, "Test KPs 47.9%\n(70/146)", fontsize=7.3, fontweight="bold", color=ACCENT_TEAL, va="center")
        ax2.text(end_x, val_kp[-1] - 2.6, "Val KPs 43.6%\n(65/149)", fontsize=7.1, color=INK_MID, va="center")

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
#   Panel b: ONLY 1 line  — Overfitting Scissor Gap Delta = Dev Pass - Test Pass (8.3% -> 18.8%)
#   Panel c: Early Co-Generalizing Rounds vs. Late Dev-Only Rounds (Bar Comparison)
# ---------------------------------------------------------------------------
def make_fig4_fitting_regime(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.3), dpi=300)

    ax1 = fig.add_axes([0.055, 0.16, 0.270, 0.72])
    ax2 = fig.add_axes([0.390, 0.16, 0.255, 0.72])
    ax3 = fig.add_axes([0.745, 0.16, 0.240, 0.72])

    ax1.text(-0.18, 1.12, "a", transform=ax1.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax1.text(-0.10, 1.11,
             "误差曲线：开发集与测试集" if zh
             else "Error: Development vs. Test",
             transform=ax1.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax2.text(-0.18, 1.12, "b", transform=ax2.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax2.text(-0.10, 1.11,
             "开发集与测试集的通过率差距（Δ）" if zh
             else "Development − Test Pass-Rate Gap (Δ)",
             transform=ax2.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax3.text(-0.34, 1.12, "c", transform=ax3.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax3.text(-0.25, 1.11,
             "两边同时提高 vs 只有开发集提高" if zh
             else "Both Improve vs. Dev-Only",
             transform=ax3.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    reqs     = np.array([r["cum_requests"] for r in TRAJ])
    dev_pass = np.array([r["dev_passed"] / 240.0 * 100 for r in TRAJ])
    tst_pass = np.array([r["test_passed"] / 96.0 * 100 for r in TRAJ])
    dev_err  = 100.0 - dev_pass
    tst_err  = 100.0 - tst_pass
    gap_arr  = dev_pass - tst_pass

    # ---- Panel a: ONLY 2 lines (Dev Error vs. Test Error) ----
    ax1.axvspan(157, 260, color=BG_PANEL, alpha=0.85, zorder=0)
    ax1.plot(reqs, tst_err, color=ACCENT_TEAL, lw=2.3, label="测试集错误率 (64.6%)" if zh else "Test Error (64.6%)", zorder=4)
    ax1.plot(reqs, dev_err, color=SLATE_1,     lw=2.1, label="开发集错误率 (45.8%)" if zh else "Dev Error (45.8%)", zorder=3)

    if zh:
        ax1.text(130, 88, "旧题不变错检查\n阻止误差反弹", fontsize=7.0, fontweight="bold", color=ACCENT_TEAL, ha="center", va="center")
        ax1.text(130, 26, "整体仍是欠拟合：\n开发集还有 45.8% 错题", fontsize=7.0, fontweight="bold", color=SLATE_1, ha="center", va="center")
    else:
        ax1.text(130, 88, "No-regression check\nblocks any rebound", fontsize=7.0, fontweight="bold", color=ACCENT_TEAL, ha="center", va="center")
        ax1.text(130, 26, "Still underfit overall:\n45.8% dev error left", fontsize=7.0, fontweight="bold", color=SLATE_1, ha="center", va="center")

    ax1.set_xlim(0, 268)
    ax1.set_ylim(0, 105)
    ax1.set_xticks([0, 85, 157, 260])
    ax1.set_xticklabels(["0\n(B0)", "85\n(R13)", "157\n(R22)", "260\n(R35)"], fontsize=7.3)
    ax1.set_xlabel("累计大模型请求次数" if zh else "Cumulative Model Requests", fontsize=7.8, color=INK_DARK)
    ax1.set_ylabel("错误率 = 100% − 通过率 (%)" if zh else "Error Rate = 100% − Pass Rate (%)", fontsize=7.8, color=INK_DARK)
    clean_axes(ax1, grid_axis="y")
    ax1.legend(loc="lower left", frameon=False, fontsize=7.1)

    # ---- Panel b: ONLY 1 line (Scissor Gap Delta) ----
    ax2.axvspan(157, 260, color=RED_PALE, alpha=0.45, zorder=0)
    ax2.axvline(157, color=SIGNAL_RED, lw=0.9, ls="--", zorder=2)
    ax2.fill_between(reqs, 0, gap_arr, color=RED_PALE, alpha=0.65, zorder=1)
    ax2.plot(reqs, gap_arr, color=SIGNAL_RED, lw=2.3, marker="o", markersize=3.0, markevery=4, zorder=4)

    ax2.scatter([157, 260], [gap_arr[21], gap_arr[-1]], color=SIGNAL_RED, s=40, zorder=5)
    if zh:
        ax2.text(78, 13.5, "前 22 轮\n两边一起提高\n差距 ≤ 8.3%", fontsize=7.0, fontweight="bold", color=SLATE_1, ha="center", va="center")
        ax2.text(202, 22.4, "第 22–35 轮\n只认练习题说法\n差距扩大到 18.8%", fontsize=7.0, fontweight="bold", color=SIGNAL_RED, ha="center", va="center")
        ax2.text(157, gap_arr[21] - 1.5, "8.3%", fontsize=7.3, fontweight="bold", color=SLATE_1, ha="center", va="top")
        ax2.text(260, gap_arr[-1] - 1.5, "18.8%", fontsize=7.5, fontweight="bold", color=SIGNAL_RED, ha="center", va="top")
    else:
        ax2.text(78, 13.5, "Rounds 1–22\nboth improve\ngap <= 8.3%", fontsize=7.0, fontweight="bold", color=SLATE_1, ha="center", va="center")
        ax2.text(202, 22.4, "Rounds 22–35\npractice-only wording\ngap widens to 18.8%", fontsize=7.0, fontweight="bold", color=SIGNAL_RED, ha="center", va="center")
        ax2.text(157, gap_arr[21] - 1.5, "8.3%", fontsize=7.3, fontweight="bold", color=SLATE_1, ha="center", va="top")
        ax2.text(260, gap_arr[-1] - 1.5, "18.8%", fontsize=7.5, fontweight="bold", color=SIGNAL_RED, ha="center", va="top")

    ax2.set_xlim(0, 268)
    ax2.set_ylim(-1, 25)
    ax2.set_xticks([0, 85, 157, 260])
    ax2.set_xticklabels(["0\n(B0)", "85\n(R13)", "157\n(R22)", "260\n(R35)"], fontsize=7.3)
    ax2.set_xlabel("累计大模型请求次数" if zh else "Cumulative Model Requests", fontsize=7.8, color=INK_DARK)
    ax2.set_ylabel("开发集与测试集通过率差距 (%)" if zh else "Dev − Test Pass-Rate Gap (%)", fontsize=7.8, color=INK_DARK)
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

    ax3.axhspan(3.5, 6.5, color=RED_PALE, alpha=0.40, zorder=0)
    ax3.barh(y_idx + 0.17, dev_d, height=0.34, color=SLATE_2, label="开发集新增" if zh else "Dev Gain")
    ax3.barh(y_idx - 0.17, tst_d, height=0.34, color=ACCENT_TEAL, label="测试集新增" if zh else "Test Gain")

    for yi, (dd, td) in enumerate(zip(dev_d, tst_d)):
        ax3.text(dd + 0.25, yi + 0.17, f"+{dd}", fontsize=7.0, color=SLATE_1, va="center")
        td_col = SIGNAL_RED if (yi in (4, 5) and td <= 1) else ACCENT_TEAL
        td_lbl = f"+{td} (仅开发涨)" if (zh and yi == 4) else (f"+{td} (Dev-only)" if (not zh and yi == 4) else f"+{td}")
        ax3.text(td + 0.25, yi - 0.17, td_lbl, fontsize=7.0, color=td_col, fontweight="bold", va="center")

    ax3.set_yticks(y_idx)
    ax3.set_yticklabels(labels_g, fontsize=7.3, color=INK_DARK)
    ax3.invert_yaxis()
    ax3.set_xlim(0, 14.5)
    ax3.set_xlabel("单轮新增通过题数" if zh else "Newly Passed Items in Round", fontsize=7.8, color=INK_DARK)
    clean_axes(ax3, grid_axis="none")
    ax3.legend(loc="lower right", frameon=False, fontsize=7.0)

    save_both(fig, "fig4_fitting_regime", zh)


# ---------------------------------------------------------------------------
# Figure 5: 14 Question Types Split into 3 Separate Side-by-Side Panels by Regime!
#   Panel a: 1. Good Fit (4 types; both Dev and Test >= 50%)
#   Panel b: 2. Surface-Phrasing Overfitting (6 types; Dev >= 50%, steep Test drop)
#   Panel c: 3. Capacity Underfitting (4 types; both Dev and Test <= 40%)
# Zero internal divider lines or floating callout boxes colliding with bars!
# ---------------------------------------------------------------------------
def make_fig5_skill_regimes(zh: bool = False):
    set_font(zh)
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
            ("a", "1. 新题也稳定（4 类，两边 ≥ 50%）", ACCENT_TEAL),
            ("b", "2. 只认练习题的说法（6 类，新题骤降）", SIGNAL_RED),
            ("c", "3. 规则不够用（4 类，两边 ≤ 40%）", SLATE_1),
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
            ("a", "1. Stable on New Questions (4 Types; Both ≥ 50%)", ACCENT_TEAL),
            ("b", "2. Practice-Only Wording (6 Types; Test Drops)", SIGNAL_RED),
            ("c", "3. Rules Not Enough (4 Types; Both ≤ 40%)", SLATE_1),
        ]

    for ax, (plet, ptitle, pcol), data in zip((ax_a, ax_b, ax_c), titles, (good_data, overfit_data, underfit_data)):
        ax.text(-0.48, 1.15, plet, transform=ax.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
        ax.text(-0.38, 1.14, ptitle, transform=ax.transAxes, fontsize=8.6, fontweight="bold", color=pcol, ha="left", va="top")

        y = np.arange(len(data))
        names = [d[0] for d in data]
        devs  = [d[1] for d in data]
        tsts  = [d[2] for d in data]

        h = 0.34
        ax.barh(y - h/2, devs, height=h, color=SLATE_2, label="开发集" if zh else "Development")
        ax.barh(y + h/2, tsts, height=h, color=ACCENT_TEAL if plet != "b" else SIGNAL_RED,
                label="测试集" if zh else "Test")

        for yi, (dv, tv) in enumerate(zip(devs, tsts)):
            ax.text(dv + 1.8, yi - h/2, f"{dv:.1f}%", fontsize=6.8, color=INK_MID, va="center")
            ax.text(tv + 1.8, yi + h/2, f"{tv:.1f}%", fontsize=6.9, fontweight="bold",
                    color=ACCENT_TEAL if plet != "b" else SIGNAL_RED, va="center")

        ax.set_yticks(y)
        ax.set_yticklabels(names, fontsize=7.6, fontweight="bold", color=INK_DARK)
        ax.invert_yaxis()
        ax.set_xlim(0, 118)
        ax.set_xticks([0, 50, 100])
        ax.set_xlabel("通过率 (%)" if zh else "Pass Rate (%)", fontsize=7.8, color=INK_DARK)
        clean_axes(ax, grid_axis="x")
        ax.legend(loc="lower right", frameon=False, fontsize=6.8)

    save_both(fig, "fig5_skill_regimes", zh)


# ---------------------------------------------------------------------------
# Figure 6: Multi-Turn Half-Pair vs. Full-Pair Drop (a) & Per-Module Net Gains (b)
# Dedicated 2-panel bar figure with generous spacing!
# ---------------------------------------------------------------------------
def make_fig6_pair_and_lanes(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 3.8), dpi=300)

    ax_a = fig.add_axes([0.07, 0.18, 0.38, 0.68])
    ax_b = fig.add_axes([0.58, 0.18, 0.40, 0.68])

    ax_a.text(-0.15, 1.14, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.09, 1.13,
              "多轮同题：至少答对一问与两问全对" if zh
              else "Multi-Turn Pairs: At Least One Side vs Both",
              transform=ax_a.transAxes, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    x_splits = np.arange(3)
    partial_rates = [31/60*100, 9/24*100, 11/24*100]  # 51.7%, 37.5%, 45.8%
    strict_rates  = [29/60*100, 4/24*100,  5/24*100]  # 48.3%, 16.7%, 20.8%

    w_bar = 0.28
    ax_a.bar(x_splits - w_bar/2, partial_rates, width=w_bar, color=SLATE_3, label="至少答对一问" if zh else "At least one side")
    ax_a.bar(x_splits + w_bar/2, strict_rates,  width=w_bar, color=ACCENT_TEAL, label="两问全对" if zh else "Both sides")

    for xi, (pr, sr) in enumerate(zip(partial_rates, strict_rates)):
        ax_a.text(xi - w_bar/2, pr + 1.5, f"{pr:.1f}%", fontsize=7.5, color=INK_MID, ha="center", va="bottom")
        ax_a.text(xi + w_bar/2, sr + 1.5, f"{sr:.1f}%", fontsize=7.6, fontweight="bold", color=ACCENT_TEAL, ha="center", va="bottom")

    ax_a.annotate("", xy=(2 + w_bar/2, 27.5), xytext=(2 + w_bar/2, 45.8),
                  arrowprops=dict(arrowstyle="->", color=SIGNAL_RED, lw=1.0))
    ax_a.text(2 + w_bar/2 + 0.06, 36.5, "−25.0%\n有一面没答对" if zh else "−25.0%\none side missed",
              fontsize=7.2, fontweight="bold", color=SIGNAL_RED, ha="left", va="center")

    ax_a.set_xticks(x_splits)
    ax_a.set_xticklabels(["开发集 (60 对)", "验证集 (24 对)", "测试集 (24 对)"] if zh
                         else ["Development (60 pairs)", "Validation (24 pairs)", "Test (24 pairs)"],
                         fontsize=8.0, fontweight="bold", color=INK_DARK)
    ax_a.set_ylim(0, 66)
    ax_a.set_ylabel("占多轮题组数比例 (%)" if zh else "Share of Multi-Turn Pairs (%)", fontsize=8.0, color=INK_DARK)
    clean_axes(ax_a, grid_axis="y")
    ax_a.legend(loc="upper right", frameon=False, fontsize=7.4)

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
              transform=ax_b.transAxes, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    my = np.arange(len(lanes_sorted))
    bar_c = [SIGNAL_RED if lane == "knowledge" else SLATE_1 for lane in lanes_sorted]
    ax_b.barh(my, [gains[lane] for lane in lanes_sorted], height=0.54, color=bar_c, alpha=0.90)

    for yi, lane in enumerate(lanes_sorted):
        note = (f"+{gains[lane]} 题 · {kept.get(lane, 0)}/{dispatched[lane]} 轮保留" if zh
                else f"+{gains[lane]} items | {kept.get(lane, 0)}/{dispatched[lane]} kept")
        ax_b.text(gains[lane] + 0.8, yi, note,
                  fontsize=7.2, color=SIGNAL_RED if lane == "knowledge" else INK_DARK,
                  fontweight="bold" if lane == "knowledge" else "normal", va="center")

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
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.1), dpi=300)

    ax_a = fig.add_axes([0.15, 0.54, 0.33, 0.36])
    ax_a.text(-0.42, 1.18, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.34, 1.17,
              "同题两问的模块打分：例 1 两问全对，例 3 反问没被认出" if zh
              else "Paired Score Comparison: Example 1 (Full Pass) vs. Example 3 (B Misses)",
              transform=ax_a.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    y_cases = np.arange(4)
    case_scores = [1.00, 1.00, 1.00, 0.15]
    case_cols   = [ACCENT_TEAL, ACCENT_TEAL, SLATE_1, SIGNAL_RED]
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
    ax_a.barh(y_cases, case_scores, height=0.52, color=case_cols, alpha=0.90)

    for yi, (sc, note) in enumerate(zip(case_scores, case_notes)):
        txt_x = 0.03 if sc >= 0.5 else sc + 0.03
        txt_col = "#FFFFFF" if sc >= 0.5 else SIGNAL_RED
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
              transform=ax_b.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    x_grp = np.arange(2)
    newly = [5, 5]
    broken = [1, 0]

    wb = 0.28
    ax_b.bar(x_grp - wb/2, newly, width=wb, color=ACCENT_TEAL)
    ax_b.bar(x_grp + wb/2, broken, width=wb, color=SIGNAL_RED)

    ax_b.text(0 - wb/2, 2.5, "新答对" if zh else "newly correct", fontsize=6.2, color="#FFFFFF", ha="center", va="center")
    ax_b.text(1 - wb/2, 2.5, "新答对" if zh else "newly correct", fontsize=6.2, color="#FFFFFF", ha="center", va="center")
    ax_b.text(0 + wb/2, 0.5, "改错" if zh else "broken", fontsize=6.2, color="#FFFFFF", ha="center", va="center")

    for xi, v in zip(x_grp - wb/2, newly):
        ax_b.text(xi, v + 0.15, f"{v}", fontsize=7.4, fontweight="bold", color=ACCENT_TEAL, ha="center", va="bottom")
    ax_b.text(0 + wb/2, 1.15, "1", fontsize=7.4, fontweight="bold", color=SIGNAL_RED, ha="center", va="bottom")
    ax_b.text(1 + wb/2, 0.10, "0", fontsize=7.4, fontweight="bold", color=INK_MUTED, ha="center", va="bottom")

    ax_b.set_xticks(x_grp)
    ax_b.set_xticklabels(["第 6 轮（常识抢答 1 道旧题）\n新答对 5，改错 1 → 撤回", "第 9 轮（个人建议类让位）\n新答对 5，改错 0 → 保留"] if zh
                         else ["Round 6 (knowledge takes over)\n5 new, 1 broken → reverted", "Round 9 (yields on personal advice)\n5 new, 0 broken → kept"],
                         fontsize=7.2, fontweight="bold", color=INK_DARK)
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
              fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    if zh:
        turns_data = [
            ("第 1 轮", "用户：「你看过《白夜》吗」", "本轮要点：承认看不了，反问剧情",
             "程序回复：\n「我没法真看剧，不过《白夜》听着挺有故事感，讲啥的呀？」", SLATE_3),
            ("第 2 轮", "用户：「你看过什么电影」", "本轮要点：转到电影类型",
             "程序回复：\n「我没法看电影，不过悬疑、科幻都能聊，你爱看哪类？」", SLATE_2),
            ("第 3 轮", "用户：「你听过什么音乐」", "本轮要点：转到音乐类型",
             "程序回复：\n「我没法真听歌，不过流行和纯音乐都能聊，你在听哪首？」", SLATE_1),
            ("第 4 轮", "用户：「《夜之向日葵》」", "本轮要点：接住歌名，反问类型",
             "程序回复：\n「《夜之向日葵》这名字好温暖好听，是纯音乐还是歌呀？」", ACCENT_TEAL),
        ]
    else:
        turns_data = [
            ("Turn 1", "User: 'Have you seen White Night?'", "Point: admit limits, ask about plot",
             "Bot:\n'I can't watch shows; what is White Night about?'", SLATE_3),
            ("Turn 2", "User: 'What films have you seen?'", "Point: move to film genres",
             "Bot:\n'I can't watch films, but mystery or sci-fi?'", SLATE_2),
            ("Turn 3", "User: 'What music have you heard?'", "Point: move to music genres",
             "Bot:\n'I can't listen, but pop or instrumental? What's on?'", SLATE_1),
            ("Turn 4", "User: 'Sunflower of the Night.'", "Point: pick up the title, ask the genre",
             "Bot:\n'Sounds warm. Instrumental or a song?'", ACCENT_TEAL),
        ]

    for idx, (t_hdr, u_txt, slot_txt, b_txt, t_col) in enumerate(turns_data):
        tx = 0.08 + idx * 3.18
        tw = 2.98
        card = mpatches.FancyBboxPatch((tx, 0.08), tw, 1.74, boxstyle="round,pad=0.02,rounding_size=0.05",
                                       facecolor=BG_PANEL if idx < 3 else TEAL_PALE,
                                       edgecolor=t_col, lw=0.9 if idx < 3 else 1.2)
        ax_c.add_patch(card)
        hdr_bar = mpatches.FancyBboxPatch((tx, 1.50), tw, 0.32, boxstyle="round,pad=0.01,rounding_size=0.04",
                                          facecolor=t_col, edgecolor="none")
        ax_c.add_patch(hdr_bar)
        ax_c.text(tx + 0.12, 1.66, t_hdr, fontsize=7.6, fontweight="bold", color="#FFFFFF", ha="left", va="center")
        ax_c.text(tx + tw - 0.10, 1.66, "通过" if zh else "pass", fontsize=6.9, color="#FFFFFF", ha="right", va="center")
        ax_c.text(tx + 0.10, 1.27, u_txt, fontsize=6.85, color=INK_DARK, ha="left", va="center")
        slot_rect = mpatches.Rectangle((tx + 0.08, 0.80), tw - 0.16, 0.30, facecolor=BG_PAPER, edgecolor=RULE_BORDER, lw=0.6)
        ax_c.add_patch(slot_rect)
        ax_c.text(tx + 0.14, 0.95, slot_txt, fontsize=6.65, fontweight="bold", color=t_col if idx > 0 else INK_MID, ha="left", va="center")
        ax_c.text(tx + 0.10, 0.43, b_txt, fontsize=6.7 if zh else 6.3, color=INK_DARK, ha="left", va="center", linespacing=1.32)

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
    print("All 8 bilingual presentation-grade figures generated with 6:3:1 OKLCH + W3C hierarchy.")
