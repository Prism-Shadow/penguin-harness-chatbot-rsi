import json
import math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# Editable vector text in both PDF and SVG (Nature / Science production spec)
plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["ps.fonttype"] = 42
plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["axes.unicode_minus"] = False

BASE_DIR = Path(__file__).resolve().parent
FIG_DIR = BASE_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

TRAJ = json.loads((BASE_DIR / "trajectory_full.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 1. W3C WCAG 2.1 Contrast & OKLCH 6:3:1 Hierarchical Color System
#    - 60% Dominant Base: Pure paper white (#FFFFFF), ultra-light cool surface
#      (#F5F7FA), hairline grid (#E2E7F0), and high-contrast slate ink (#1E2530).
#    - 30% Structural Layer: Single-hue Slate-Blue lightness ramp (H ~ 248 deg,
#      stepped CIE L* from 31 to 88) for development context, categories & structure.
#    - 10% Focal Accent: Verdigris Teal (#0B7A6E) exclusively for unseen Test
#      generalization results, plus sparse Proofreader Red (#B83B2E) for errors.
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
RULE_GRID   = oklch_to_hex(0.915, 0.008, 248)  # #DFE4EC hairline grid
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
SIGNAL_RED  = oklch_to_hex(0.485, 0.142, 26)   # Proofreader Red (R06 revert / conflict / drop, 6.2:1)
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


def clean_axes(ax, grid_axis: str = "x"):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(RULE_BORDER)
    ax.spines["bottom"].set_color(RULE_BORDER)
    ax.spines["left"].set_linewidth(0.75)
    ax.spines["bottom"].set_linewidth(0.75)
    ax.tick_params(axis="both", colors=INK_MID, labelsize=8.0, length=3.0, width=0.75)
    if grid_axis in ("x", "y", "both"):
        ax.grid(True, axis=grid_axis, color=RULE_GRID, lw=0.6, ls="--", zorder=0)
    ax.set_axisbelow(True)


def save_both(fig, stem: str, zh: bool):
    suffix = "_zh" if zh else ""
    fig.savefig(FIG_DIR / f"{stem}{suffix}.pdf", bbox_inches="tight", pad_inches=0.06)
    fig.savefig(FIG_DIR / f"{stem}{suffix}.svg", bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Figure 1: Visual System Pipeline (a), Turn-Slice Filter (b), & 5-Tier Score Competition (c)
# No top banner! Uses Nature-style lowercase bold panel letters a, b, c.
# ---------------------------------------------------------------------------
def make_fig1_overview(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.4), dpi=300)

    # Top panel a: Coordinate canvas for the Development Loop -> Version Timeline -> Sealed Test
    ax_a = fig.add_axes([0.01, 0.50, 0.98, 0.48])
    ax_a.set_xlim(0, 12.8)
    ax_a.set_ylim(0, 3.1)
    ax_a.axis("off")

    # Panel letter 'a'
    ax_a.text(0.05, 2.95, "a", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(0.32, 2.93,
              "开发阶段的自动改代码闭环与封存题库隔离（左：34 轮开发迭代；右：开发结束后盲测一次）" if zh
              else "Development Loop & Unseen Split Isolation (Left: 34 coding rounds; Right: one-shot evaluation after lock)",
              fontsize=9.2, fontweight="bold", color=INK_DARK, ha="left", va="top")

    # 60% quiet background zone for Development Loop (left)
    dev_bg = mpatches.FancyBboxPatch((0.08, 0.15), 8.55, 2.48, boxstyle="round,pad=0.04,rounding_size=0.08",
                                     facecolor=BG_PANEL, edgecolor=RULE_BORDER, lw=0.8)
    ax_a.add_patch(dev_bg)

    # Step nodes inside Development Loop (30% Slate structural hierarchy)
    def step_box(ax, x, y, w, h, step_num, title, sub, col=SLATE_1, bg=BG_PAPER, lw=0.9):
        box = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.05",
                                      facecolor=bg, edgecolor=col, lw=lw)
        ax.add_patch(box)
        # Small circle badge for step number
        circ = mpatches.Circle((x + 0.24, y + h - 0.24), 0.13, facecolor=col, edgecolor="none")
        ax.add_patch(circ)
        ax.text(x + 0.24, y + h - 0.24, step_num, fontsize=7.5, fontweight="bold", color="#FFFFFF", ha="center", va="center")
        ax.text(x + 0.44, y + h - 0.24, title, fontsize=8.3, fontweight="bold", color=INK_DARK, ha="left", va="center")
        ax.text(x + 0.16, y + 0.26, sub, fontsize=7.4, color=INK_MID, ha="left", va="center", linespacing=1.35)

    if zh:
        step_box(ax_a, 0.26, 1.48, 2.38, 0.96, "1", "公开开发题查错", "运行 240 道开发题 + 45 个四轮测试\n按错题类型分派给对应模块", SLATE_1)
        step_box(ax_a, 3.04, 1.48, 2.48, 0.96, "2", "6 个代码模块修改", "每轮并发修改各自目录代码\n34 轮累计调用大模型 260 次", SLATE_1)
        step_box(ax_a, 5.92, 1.48, 2.50, 0.96, "3", "旧题零变错检查", "重跑全部 240 题：得分增加则保留\n哪怕 1 道旧题变错也立即撤回", SLATE_1)
    else:
        step_box(ax_a, 0.26, 1.48, 2.38, 0.96, "1", "Diagnose Dev Errors", "Run 240 dev items + 45 4-turn checks\nGroup failed items by module", SLATE_1)
        step_box(ax_a, 3.04, 1.48, 2.48, 0.96, "2", "Edit 6 Code Modules", "Parallel edits in module folders\n34 rounds, 260 model requests", SLATE_1)
        step_box(ax_a, 5.92, 1.48, 2.50, 0.96, "3", "No-Regression Check", "Re-run all 240 items: keep if gain > 0\nRevert immediately if any item breaks", SLATE_1)

    # Arrows between Step 1 -> 2 -> 3
    arr_style = dict(arrowstyle="-|>,head_width=0.16,head_length=0.24", lw=1.1, color=SLATE_1)
    ax_a.annotate("", xy=(3.02, 1.96), xytext=(2.66, 1.96), arrowprops=arr_style)
    ax_a.annotate("", xy=(5.90, 1.96), xytext=(5.54, 1.96), arrowprops=arr_style)

    # Bottom of Dev Zone: Visual Git Commit Progression Bar (32 Kept vs 1 Reverted at R06)
    track_bg = mpatches.Rectangle((0.26, 0.32), 5.30, 0.82, facecolor=BG_PAPER, edgecolor=RULE_BORDER, lw=0.75)
    ax_a.add_patch(track_bg)
    ax_a.text(0.40, 0.94,
              "保留路径（32/34 轮通过，94.1%）：版本推进 B0 → R35" if zh else "Kept Path (32/34 rounds, 94.1%): Advances Git HEAD (B0 → R35)",
              fontsize=7.7, fontweight="bold", color=SLATE_1, ha="left", va="center")

    # Draw mini visual milestone blocks along the progression track
    milestones = [("B0", "0/240", SLATE_4, INK_MID),
                  ("R04", "16/240", SLATE_3, INK_DARK),
                  ("R13", "51/240", SLATE_2, "#FFFFFF"),
                  ("R27", "100/240", SLATE_1, "#FFFFFF"),
                  ("R35", "130/240", SLATE_1, "#FFFFFF")]
    for idx, (m_lbl, m_sc, m_bg, m_fg) in enumerate(milestones):
        mx = 0.40 + idx * 1.02
        mr = mpatches.FancyBboxPatch((mx, 0.42), 0.84, 0.34, boxstyle="round,pad=0.01,rounding_size=0.03",
                                     facecolor=m_bg, edgecolor="none")
        ax_a.add_patch(mr)
        ax_a.text(mx + 0.42, 0.59, f"{m_lbl} ({m_sc})", fontsize=6.8, fontweight="bold", color=m_fg, ha="center", va="center")
        if idx < len(milestones) - 1:
            ax_a.plot([mx + 0.86, mx + 1.00], [0.59, 0.59], color=SLATE_2, lw=1.0)

    # Right of bottom track: Sparse Red callout for the single reverted round R06 -> R09 fix
    rev_box = mpatches.Rectangle((5.80, 0.32), 2.62, 0.82, facecolor=BG_PAPER, edgecolor=SIGNAL_RED, lw=0.85, ls="--")
    ax_a.add_patch(rev_box)
    ax_a.text(5.94, 0.94,
              "退回路径（第 6 轮误伤 6 题）" if zh else "Reverted Path (Round 6 broke 6 items)",
              fontsize=7.6, fontweight="bold", color=SIGNAL_RED, ha="left", va="center")
    ax_a.text(5.94, 0.56,
              "撤回代码并把原因写入 SKILL.md\n→ 第 9 轮按规则修复（+5 题，0 变错）" if zh
              else "Auto-reverted & logged in SKILL.md\n→ Fixed in Round 9 (+5 items, 0 broken)",
              fontsize=7.0, color=INK_MID, ha="left", va="center", linespacing=1.3)

    # Orthogonal routing from Step 3 down to Kept (left) and Reverted (right) in the middle of the gap (y=1.31)
    ax_a.plot([6.55, 6.55, 2.90], [1.48, 1.31, 1.31], color=SLATE_1, lw=0.95)
    ax_a.annotate("", xy=(2.90, 1.14), xytext=(2.90, 1.32),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.18", lw=0.95, color=SLATE_1))
    ax_a.annotate("", xy=(7.15, 1.14), xytext=(7.15, 1.48),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.18", lw=0.95, color=SIGNAL_RED))

    # Isolation Boundary (Vertical dashed line at x = 8.88)
    ax_a.plot([8.88, 8.88], [0.15, 2.68], color=INK_MID, lw=1.1, ls=(0, (4, 3)))
    ax_a.text(8.88, 2.72,
              "封存隔离线" if zh else "Isolation Line",
              fontsize=7.5, fontweight="bold", color=INK_MID, ha="center", va="bottom")

    # Right side of Panel a: Validation (30% Slate-2) & Held-Out Test (10% Focal Teal!)
    if zh:
        step_box(ax_a, 9.15, 1.48, 3.50, 0.96, "4", "验证集（96 题，开发后选版本）",
                 "开发结束后解封运行一次，选出 R35 版本\n整题通过 31/96 (32.3%)｜要点 65/149 (43.6%)", SLATE_2)
        step_box(ax_a, 9.15, 0.25, 3.50, 0.96, "5", "独立测试集（96 题，最终盲测）",
                 "锁定 dfa1e66d6036 后在全新题目上盲测：\n整题通过 34/96 (35.4%)｜要点 70/146 (47.9%)", ACCENT_TEAL, bg=TEAL_PALE, lw=1.2)
    else:
        step_box(ax_a, 9.15, 1.48, 3.50, 0.96, "4", "Validation Set (96 Items, Pick Version)",
                 "Run once after coding ends; selects R35\nPassed 31/96 (32.3%) | Keypoints 65/149 (43.6%)", SLATE_2)
        step_box(ax_a, 9.15, 0.25, 3.50, 0.96, "5", "Test Set (96 Items, Final Blind Eval)",
                 "Tested once after locking commit dfa1e66d6036:\nPassed 34/96 (35.4%) | Keypoints 70/146 (47.9%)", ACCENT_TEAL, bg=TEAL_PALE, lw=1.2)

    ax_a.annotate("", xy=(9.13, 1.96), xytext=(8.44, 1.96),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.16,head_length=0.24", lw=1.1, color=INK_DARK))
    ax_a.annotate("", xy=(10.90, 1.23), xytext=(10.90, 1.46),
                  arrowprops=dict(arrowstyle="-|>,head_width=0.16,head_length=0.24", lw=1.1, color=ACCENT_TEAL))

    # ================= BOTTOM HALF: Panel b (Left) & Panel c (Right) =================
    ax_b = fig.add_axes([0.01, 0.02, 0.42, 0.44])
    ax_b.set_xlim(0, 5.4)
    ax_b.set_ylim(0, 2.5)
    ax_b.axis("off")

    ax_b.text(0.05, 2.38, "b", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_b.text(0.32, 2.36,
              "运行第一步：只读用户发言（跳过模型历史回复）" if zh
              else "Runtime Step 1: Slice User Turns Only (history[0::2])",
              fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    # Visual turn filter diagram
    turns = [("用户 1", True), ("程序 1", False), ("用户 2", True), ("程序 2", False), ("用户 3", True)] if zh else \
            [("User 1", True), ("Bot 1", False), ("User 2", True), ("Bot 2", False), ("User 3", True)]
    for i, (t_lbl, keep) in enumerate(turns):
        tx = 0.15 + i * 1.02
        ty = 1.68
        rect = mpatches.FancyBboxPatch((tx, ty), 0.88, 0.34, boxstyle="round,pad=0.01,rounding_size=0.04",
                                       facecolor=SLATE_1 if keep else BG_PANEL,
                                       edgecolor=SLATE_1 if keep else RULE_BORDER, lw=0.85)
        ax_b.add_patch(rect)
        ax_b.text(tx + 0.44, ty + 0.17, t_lbl, fontsize=7.6, fontweight="bold" if keep else "normal",
                  color="#FFFFFF" if keep else INK_MUTED, ha="center", va="center")
        if not keep:
            ax_b.plot([tx + 0.10, tx + 0.78], [ty + 0.06, ty + 0.28], color=SIGNAL_RED, lw=1.1)
        else:
            # Converging arrows down to the extracted state card
            ax_b.annotate("", xy=(2.60, 1.24), xytext=(tx + 0.44, ty - 0.02),
                          arrowprops=dict(arrowstyle="-|>,head_width=0.12,head_length=0.18", lw=0.85, color=SLATE_2))

    # Extracted state table card at bottom of Panel b
    state_card = mpatches.FancyBboxPatch((0.15, 0.14), 5.00, 1.06, boxstyle="round,pad=0.02,rounding_size=0.05",
                                         facecolor=BG_PANEL, edgecolor=SLATE_2, lw=0.85)
    ax_b.add_patch(state_card)
    if zh:
        ax_b.text(0.30, 1.00, "bot/memory.py 提取共享字典（避免程序自己的旧回复污染状态）：", fontsize=7.6, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(0.30, 0.72, "• 数字与规则：金额 [128元, 32元]、满减门槛 (满150减30)、时间段、人数", fontsize=7.3, color=INK_DARK, ha="left", va="center")
        ax_b.text(0.30, 0.48, "• 限制条件：否定要求（如「不能打孔」「不吃香菜」）、字数上限（如 30 字内）", fontsize=7.3, color=INK_DARK, ha="left", va="center")
        ax_b.text(0.30, 0.26, "• 最新改动：若用户最后一句改了预算或人数，自动覆盖前面的旧数值", fontsize=7.3, color=INK_MID, ha="left", va="center")
    else:
        ax_b.text(0.30, 1.00, "bot/memory.py builds shared state dict (prevents self-pollution):", fontsize=7.6, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(0.30, 0.72, "• Numbers & rules: amounts [128, 32], thresholds (spend 150 save 30), time, headcount", fontsize=7.3, color=INK_DARK, ha="left", va="center")
        ax_b.text(0.30, 0.48, "• Constraints: negative rules ('no wall drilling', 'no cilantro'), word limits", fontsize=7.3, color=INK_DARK, ha="left", va="center")
        ax_b.text(0.30, 0.26, "• Latest revision: new numbers in the final user turn override earlier turns", fontsize=7.3, color=INK_MID, ha="left", va="center")

    # Panel c (Bottom-Right): Quantitative 5-Tier Priority Score Bar Chart
    ax_c = fig.add_axes([0.56, 0.08, 0.42, 0.34])
    ax_c.text(-0.28, 1.14, "c", transform=ax_c.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_c.text(-0.22, 1.13,
              "运行第二步：各模块并行打分，按 5 档优先级选最高分输出" if zh
              else "Runtime Step 2: Parallel Module Scoring Across 5 Priority Tiers",
              transform=ax_c.transAxes, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    tiers_y = np.arange(5)
    scores = [1.00, 0.85, 0.65, 0.53, 0.15]
    bar_cols = [ACCENT_TEAL, SLATE_1, SLATE_2, SLATE_3, SLATE_4]
    if zh:
        tier_names = [
            "第 1 档：精确规则匹配",
            "第 2 档：承接上文追问",
            "第 3 档：写通知 / 说明限制",
            "第 4 档：收纳建议 / 日程",
            "第 5 档：保底自然接话",
        ]
        tier_descs = [
            "1.00 分｜算账、追问缺失条件、格式转换、常识直接命中",
            "0.85 分｜接上前面问过的预算、人数或刚修改的要求",
            "0.65 分｜写请假条/通知，或礼貌说明无法替人做体力活",
            "0.53 分｜给居家整理建议、检查日程表时间冲突",
            "0.15 分｜未命中特定规则时顺着话题接一句（0% 拒答率）",
        ]
    else:
        tier_names = [
            "Tier 1: Exact Rule Match",
            "Tier 2: Multi-Turn Follow-Up",
            "Tier 3: Notice / Limit Reply",
            "Tier 4: Tidying / Schedule",
            "Tier 5: Gentle Fallback",
        ]
        tier_descs = [
            "1.00 | Math, missing-info question, format, or factual QA",
            "0.85 | Follows up on prior budget, headcount, or revision",
            "0.65 | Drafts a notice/leave note or states physical limits",
            "0.53 | Home organization tips & schedule conflict checks",
            "0.15 | Natural fallback when no specific rule matches",
        ]

    # Full-width light track behind bars
    ax_c.barh(tiers_y, [1.0]*5, height=0.52, color=BG_PANEL, edgecolor="none", zorder=1)
    ax_c.barh(tiers_y, scores, height=0.52, color=bar_cols, edgecolor="none", zorder=2)

    for yi, (sc, desc) in enumerate(zip(scores, tier_descs)):
        ax_c.text(0.02, yi, desc, fontsize=7.1, fontweight="bold" if yi == 0 else "normal",
                  color="#FFFFFF" if yi in (0, 1) else INK_DARK, ha="left", va="center", zorder=4)

    ax_c.set_yticks(tiers_y)
    ax_c.set_yticklabels(tier_names, fontsize=7.8, fontweight="bold", color=INK_DARK)
    ax_c.invert_yaxis()
    ax_c.set_xlim(0, 1.05)
    ax_c.set_xticks([0.0, 0.15, 0.50, 0.65, 0.85, 1.00])
    ax_c.set_xlabel("模块输出优先级分数（bot/bot.py 选择最高分返回）" if zh else "Priority Score (bot/bot.py returns highest-scoring candidate)",
                    fontsize=7.8, color=INK_MID)
    clean_axes(ax_c, grid_axis="x")

    save_both(fig, "fig1_overview", zh)


# ---------------------------------------------------------------------------
# Figure 2: True-Scale Split Proportions & 14-Skill Breakdown (a)
#           + Paired A/B Decision Tree & Anti-Guessing Payoff Matrix (b)
# Uses cohesive 6:3:1 Slate-Blue lightness ramp + Teal/Red payoff matrix.
# ---------------------------------------------------------------------------
def make_fig2_dataset(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 4.8), dpi=300)

    # Panel a (Left): True-scale horizontal stacked bar chart (240 vs 96 vs 96) + 14-skill breakdown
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

    # Cohesive 3-step Slate lightness ramp (30% structural layer)
    ax_a.barh(splits_y, m_counts, height=0.52, color=SLATE_1, edgecolor="#FFFFFF", lw=0.8, label=l1)
    ax_a.barh(splits_y, o_counts, left=m_counts, height=0.52, color=SLATE_2, edgecolor="#FFFFFF", lw=0.8, label=l2)
    ax_a.barh(splits_y, e_counts, left=m_counts + o_counts, height=0.52, color=SLATE_3, edgecolor="#FFFFFF", lw=0.8, label=l3)

    # Direct data labels
    for i, (mc, oc, ec) in enumerate(zip(m_counts, o_counts, e_counts)):
        tot = mc + oc + ec
        kps = [388, 149, 146][i]
        ax_a.text(mc / 2, i, f"{mc}", fontsize=7.5, fontweight="bold", color="#FFFFFF", ha="center", va="center")
        ax_a.text(mc + oc / 2, i, f"{oc}", fontsize=7.5, fontweight="bold", color="#FFFFFF", ha="center", va="center")
        ax_a.text(mc + oc + ec / 2, i, f"{ec}", fontsize=7.3, fontweight="bold", color=INK_DARK, ha="center", va="center")
        lbl_end = f"共 {tot} 题 ({kps} 要点)" if zh else f"{tot} items ({kps} KPs)"
        ax_a.text(tot + 5, i, lbl_end, fontsize=7.5, fontweight="bold", color=INK_DARK, ha="left", va="center")

    ax_a.set_yticks(splits_y)
    ax_a.set_yticklabels(["开发集\n(公开改代码)", "验证集\n(开发后选版)", "测试集\n(最终考新题)"] if zh
                         else ["Development\n(Public coding)", "Validation\n(Pick snapshot)", "Test Set\n(Final blind)"],
                         fontsize=7.8, fontweight="bold", color=INK_DARK)
    ax_a.invert_yaxis()
    ax_a.set_xlim(0, 315)
    ax_a.set_xlabel("主评测题目数量（道）" if zh else "Number of Benchmark Dialogues", fontsize=7.8, color=INK_MID)
    clean_axes(ax_a, grid_axis="x")
    ax_a.legend(loc="lower right", frameon=False, fontsize=7.3)

    # Bottom-Left under Panel a: Visual 14-Type Breakdown Matrix (shows exact n per question type)
    ax_a2 = fig.add_axes([0.01, 0.04, 0.47, 0.36])
    ax_a2.set_xlim(0, 6.0)
    ax_a2.set_ylim(0, 2.1)
    ax_a2.axis("off")

    hdr_a2 = "14 类细分题目的题量分布（开发集 / 验证集 / 测试集每类题数完全同比例）：" if zh else "Exact Item Counts Across All 14 Question Types (Dev / Val / Test):"
    ax_a2.text(0.05, 1.92, hdr_a2, fontsize=7.8, fontweight="bold", color=INK_DARK, ha="left", va="center")

    if zh:
        groups_a2 = [
            (SLATE_1, "多轮对话（6 类成对 A/B 题）", "每类：开发 20 题(10对)｜验证 8 题(4对)｜测试 8 题(4对)",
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

    # ---------------- Panel b (Right): Paired A/B Tree & Strategy Payoff Matrix ----------------
    ax_b = fig.add_axes([0.52, 0.04, 0.47, 0.86])
    ax_b.set_xlim(0, 6.2)
    ax_b.set_ylim(0, 4.4)
    ax_b.axis("off")

    ax_b.text(0.02, 4.28, "b", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_b.text(0.28, 4.26,
              "同题正反两问（A 问 / B 问）与防蒙混判分矩阵" if zh
              else "Paired Opposite Questions (A / B) & Anti-Guessing Payoff Matrix",
              fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    # Top of Panel b: Visual branching diagram (y: 2.30 to 3.95)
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

    # Branches A and B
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
        ax_b.text(2.78, 3.77, "A 问（凑够满减）：「再加 32 元猫砂，实付？」", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 3.45, "[必含要点] 130元   ｜   [禁用冲突词] 160元、未达", fontsize=7.1, color=INK_MID, ha="left", va="center")
        ax_b.text(2.78, 2.87, "B 问（未达满减）：「再加 18 元逗猫棒，实付？」", fontsize=7.5, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
        ax_b.text(2.78, 2.55, "[必含要点] 146元   ｜   [禁用冲突词] 116元、满减后", fontsize=7.1, color=INK_MID, ha="left", va="center")
    else:
        ax_b.text(2.78, 3.77, "Question A (Meets 150): 'Add 32 RMB litter; net pay?'", fontsize=7.5, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax_b.text(2.78, 3.45, "[Must hit] 130 RMB   |   [Forbidden] 160 RMB, short", fontsize=7.1, color=INK_MID, ha="left", va="center")
        ax_b.text(2.78, 2.87, "Question B (Below 150): 'Add 18 RMB toy; net pay?'", fontsize=7.5, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
        ax_b.text(2.78, 2.55, "[Must hit] 146 RMB   |   [Forbidden] 116 RMB, after discount", fontsize=7.1, color=INK_MID, ha="left", va="center")

    # Bottom of Panel b: Visual 3-Row Strategy Payoff Matrix (shows WHY guessing/stuffing fails!)
    ax_b.text(0.05, 2.04,
              "三种作答方式在同题两问下的判分结果对比：" if zh else "How Three Answering Strategies Score Under Paired A/B Grading:",
              fontsize=7.8, fontweight="bold", color=INK_DARK, ha="left", va="center")

    # Draw matrix table headers and rows
    mx_cols = [0.05, 2.35, 3.55, 4.75, 6.10]
    ax_b.plot([mx_cols[0], mx_cols[-1]], [1.84, 1.84], color=INK_DARK, lw=0.9)
    ax_b.plot([mx_cols[0], mx_cols[-1]], [1.52, 1.52], color=RULE_BORDER, lw=0.7)

    m_hdrs = ["程序作答方式", "A 问判分", "B 问判分", "整组配对得分"] if zh else ["Answering Strategy", "Question A", "Question B", "Pair Score"]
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
        ax_b.plot([mx_cols[0], mx_cols[-1]], [y_bot, y_bot], color=RULE_GRID if ri < 2 else INK_DARK, lw=0.6 if ri < 2 else 0.9)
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
# Figure 3: Learning Curve & Overfitting/Underfitting Diagnosis (a, b, c)
#   Panel a: Pass-rate trajectory with R22 (157 reqs) Scissor-Gap inflection
#   Panel b: Classic ML Error-Rate view (100% - Pass%) & Generalization Gap (Delta)
#   Panel c: Early/Mid Co-Generalizing Rounds vs. Late Dev-Only Overfitting Rounds
# ---------------------------------------------------------------------------
def make_fig3_trajectory(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.1), dpi=300)

    ax1 = fig.add_axes([0.055, 0.12, 0.485, 0.78])
    ax2 = fig.add_axes([0.650, 0.56, 0.330, 0.34])
    ax3 = fig.add_axes([0.650, 0.11, 0.330, 0.34])

    ax1.text(-0.11, 1.09, "a", transform=ax1.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax1.text(-0.06, 1.08,
             "通过率曲线与第 22 轮（157 次请求）「剪刀差」拐点" if zh
             else "Pass-Rate Trajectory & Round 22 (157 Reqs) Scissor-Gap Inflection",
             transform=ax1.transAxes, fontsize=9.0, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax2.text(-0.22, 1.18, "b", transform=ax2.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax2.text(-0.15, 1.17,
             "误差曲线视角（错误率 100%−通过率 与泛化差距 Δ）" if zh
             else "ML Error-Curve View (Error Rate & Generalization Gap Δ)",
             transform=ax2.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    ax3.text(-0.22, 1.16, "c", transform=ax3.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax3.text(-0.15, 1.15,
             "前中期同步泛化轮次 vs 后期开发集独涨轮次" if zh
             else "Early Co-Generalizing Rounds vs. Late Dev-Only Rounds",
             transform=ax3.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    reqs = np.array([r["cum_requests"] for r in TRAJ])
    dev_pass = np.array([r["dev_passed"] / 240.0 * 100 for r in TRAJ])
    dev_kp   = np.array([r["dev_keypoints"] / 388.0 * 100 for r in TRAJ])
    val_pass = np.array([r["val_passed"] / 96.0 * 100 for r in TRAJ])
    tst_pass = np.array([r["test_passed"] / 96.0 * 100 for r in TRAJ])
    tst_kp   = np.array([r["test_keypoints"] / 146.0 * 100 for r in TRAJ])

    # Shade the two fitting regimes on ax1: B0-R22 (0-157 reqs) vs R22-R35 (157-260 reqs)
    ax1.axvspan(0, 157, color=BG_PANEL, alpha=0.80, zorder=0)
    ax1.axvline(157, color=SIGNAL_RED, lw=1.0, ls="--", zorder=2)

    # Shade the Scissor Gap between Dev Passed and Test Passed after R22 (index 21 -> end)
    ax1.fill_between(reqs[21:], tst_pass[21:], dev_pass[21:], color=RED_PALE, alpha=0.75, zorder=1)
    ax1.fill_between(reqs[:22], tst_pass[:22], dev_pass[:22], color=SLATE_4, alpha=0.45, zorder=1)

    if zh:
        ax1.text(75.0, 65.8, "阶段 I–II（B0–R22）：良性同步拟合\n开发 33.3% / 测试 25.0%（差距 8.3%）",
                 fontsize=6.5, fontweight="bold", color=SLATE_1, ha="center", va="top")
        ax1.text(161.0, 65.8, "阶段 III（R22–R35）：局部过拟合抬头\n开发 +20.9% / 测试 +10.4%（剪刀差 18.8%）",
                 fontsize=6.5, fontweight="bold", color=SIGNAL_RED, ha="left", va="top")
    else:
        ax1.text(75.0, 65.8, "Phases I–II (B0–R22): Co-Fitting\nDev 33.3% / Test 25.0% (Gap 8.3%)",
                 fontsize=6.5, fontweight="bold", color=SLATE_1, ha="center", va="top")
        ax1.text(161.0, 65.8, "Phase III (R22–R35): Overfitting Rise\nDev +20.9% / Test +10.4% (Gap 18.8%)",
                 fontsize=6.5, fontweight="bold", color=SIGNAL_RED, ha="left", va="top")

    # 30% Structural Context Curves (Dev in Slate-1/Slate-2, Val in Slate-3)
    ax1.plot(reqs, dev_kp,   color=SLATE_2, lw=1.25, ls="--", zorder=3)
    ax1.plot(reqs, dev_pass, color=SLATE_1, lw=2.0, ls="-", marker="o", markersize=2.8, markevery=3, zorder=4)
    ax1.plot(reqs, val_pass, color=SLATE_3, lw=1.5, ls="-", marker="s", markersize=2.4, markevery=4, zorder=3)

    # 10% Focal Accent Hero Curves (Held-Out Test in Verdigris Teal!)
    ax1.plot(reqs, tst_kp,   color=ACCENT_TEAL, lw=1.5, ls="--", zorder=5)
    ax1.plot(reqs, tst_pass, color=ACCENT_TEAL, lw=2.4, ls="-", marker="D", markersize=3.5, markevery=3, zorder=6)

    # Vertical double-arrow showing the 18.8% Scissor Gap at R35 (x=256), label in open center of pink band
    ax1.annotate("", xy=(256, dev_pass[-1] - 0.5), xytext=(256, tst_pass[-1] + 0.5),
                 arrowprops=dict(arrowstyle="<->", color=SIGNAL_RED, lw=1.0), zorder=7)
    ax1.text(228, 38.5,
             "剪刀差 Δ=18.8%" if zh else "Scissor Gap Δ=18.8%",
             fontsize=6.6, fontweight="bold", color=SIGNAL_RED, ha="center", va="center", zorder=7)

    # Direct right-edge labels
    end_x = reqs[-1] + 4
    if zh:
        end_labels = [
            (dev_kp[-1] + 0.4,   "开发集要点 60.1% (233/388)", SLATE_2,     "normal"),
            (dev_pass[-1] - 0.4, "开发集整题 54.2% (130/240)", SLATE_1,     "bold"),
            (tst_kp[-1] + 0.6,   "测试集要点 47.9% (70/146)",  ACCENT_TEAL, "bold"),
            (tst_pass[-1] + 0.8, "测试集整题 35.4% (34/96)",   ACCENT_TEAL, "bold"),
            (val_pass[-1] - 1.2, "验证集整题 32.3% (31/96)",   INK_MID,     "normal"),
        ]
    else:
        end_labels = [
            (dev_kp[-1] + 0.4,   "Dev Keypoints 60.1% (233/388)", SLATE_2,     "normal"),
            (dev_pass[-1] - 0.4, "Dev Passed 54.2% (130/240)",    SLATE_1,     "bold"),
            (tst_kp[-1] + 0.6,   "Test Keypoints 47.9% (70/146)", ACCENT_TEAL, "bold"),
            (tst_pass[-1] + 0.8, "Test Passed 35.4% (34/96)",     ACCENT_TEAL, "bold"),
            (val_pass[-1] - 1.2, "Val Passed 32.3% (31/96)",      INK_MID,     "normal"),
        ]
    for y_pos, txt, col, wt in end_labels:
        ax1.text(end_x, y_pos, txt, fontsize=7.1, color=col, fontweight=wt, ha="left", va="center")

    # Key event callouts: R04 (21 reqs) & R06* (33 reqs)
    r04_req, r04_y = TRAJ[3]["cum_requests"], dev_pass[3]
    ax1.scatter([r04_req], [r04_y], color=SLATE_1, s=34, zorder=7)
    ax1.annotate("R04 (21次请求)\n45个四轮测试全过" if zh else "R04 (21 reqs)\n45/45 live checks",
                 xy=(r04_req, r04_y), xytext=(r04_req + 5, 25.5),
                 fontsize=6.8, color=SLATE_1, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=SLATE_1, lw=0.85))

    r06_req, r06_y = TRAJ[5]["cum_requests"], dev_pass[5]
    ax1.scatter([r06_req], [r06_y], color=SIGNAL_RED, s=44, marker="x", lw=1.8, zorder=8)
    ax1.annotate("R06* (33次请求)\n误伤旧题被自动撤回" if zh else "R06* (33 reqs)\nReverted; 0 score drop",
                 xy=(r06_req, r06_y), xytext=(r06_req + 16, r06_y - 7.5),
                 fontsize=6.8, color=SIGNAL_RED, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=SIGNAL_RED, lw=0.85))

    ax1.set_xlim(-5, 372)
    ax1.set_ylim(-2, 68)
    ax1.set_xticks([0, 50, 100, 157, 200, 260])
    ax1.set_xticklabels(["0\n(B0)", "50\n(R08)", "100\n(R14)", "157\n(R22)", "200\n(R28)", "260\n(R35)"], fontsize=7.4)
    ax1.set_xlabel("累计调用大模型请求次数（括号内为对应轮次）" if zh else "Cumulative Model Requests (with corresponding round)",
                   fontsize=8.0, color=INK_DARK)
    ax1.set_ylabel("通过率 / 要点命中率 (%)" if zh else "Pass / Keypoint Hit Rate (%)", fontsize=8.0, color=INK_DARK)
    clean_axes(ax1, grid_axis="y")
    ax1.spines["bottom"].set_bounds(0, 260)
    ax1.spines["left"].set_bounds(0, 60)

    # ---------------- Panel b (Top-Right): Classic ML Error Curve (100% - Pass%) & Gap ----------------
    dev_err = 100.0 - dev_pass
    tst_err = 100.0 - tst_pass
    gap_arr = dev_pass - tst_pass

    ax2.axvline(157, color=SIGNAL_RED, lw=0.85, ls="--", zorder=2)
    ax2.plot(reqs, tst_err, color=ACCENT_TEAL, lw=2.0, ls="-", label="测试集错误率 (64.6%)" if zh else "Test Error (64.6%)", zorder=5)
    ax2.plot(reqs, dev_err, color=SLATE_1,     lw=1.8, ls="-", label="开发集错误率 (45.8%)" if zh else "Dev Error (45.8%)", zorder=4)
    ax2.fill_between(reqs, 0, gap_arr, color=RED_PALE, alpha=0.85, zorder=2)
    ax2.plot(reqs, gap_arr, color=SIGNAL_RED,  lw=1.4, ls="-", label="过拟合剪刀差 Δ (18.8%)" if zh else "Overfitting Gap Δ (18.8%)", zorder=4)

    if zh:
        ax2.text(6, 38, "整体仍属欠拟合：\n开发集尚有 45.8% 错题", fontsize=6.6, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax2.text(162, 82, "零变错门禁阻止测试误差上翘\n但后期窄正则使斜率变平", fontsize=6.5, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
        ax2.text(256, 22, "Δ=18.8%", fontsize=6.7, fontweight="bold", color=SIGNAL_RED, ha="right", va="bottom")
    else:
        ax2.text(6, 38, "Overall Underfitting:\n45.8% Dev error remains", fontsize=6.6, fontweight="bold", color=SLATE_1, ha="left", va="center")
        ax2.text(162, 82, "Gate blocks U-turn;\nnarrow regex flattens Test", fontsize=6.5, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
        ax2.text(256, 22, "Δ=18.8%", fontsize=6.7, fontweight="bold", color=SIGNAL_RED, ha="right", va="bottom")

    ax2.set_xlim(0, 265)
    ax2.set_ylim(0, 105)
    ax2.set_xticks([0, 50, 100, 157, 200, 260])
    ax2.set_xticklabels(["0", "50", "100", "157 (R22)", "200", "260"], fontsize=7.0)
    ax2.set_ylabel("错误率 / 差距 (%)" if zh else "Error Rate / Gap (%)", fontsize=7.5, color=INK_DARK)
    clean_axes(ax2, grid_axis="y")
    ax2.legend(loc="lower left", frameon=False, fontsize=6.5, bbox_to_anchor=(0.0, 0.02))

    # ---------------- Panel c (Bottom-Right): Early Co-Generalizing vs Late Dev-Only Rounds ----------------
    lane_zh_map = {
        "answer_routing": "默认接话",
        "formatting": "格式拟稿",
        "followup": "追问承接",
        "reasoning": "算账时间",
        "knowledge": "常识问答",
        "dialogue_state": "状态提取",
    }
    selected_rounds = ["R04", "R08", "R13", "R19", "R22", "R27", "R30", "R35"]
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

    ax3.axhspan(4.5, 7.5, color=RED_PALE, alpha=0.45, zorder=0)
    ax3.axhline(4.5, color=SIGNAL_RED, lw=0.8, ls="--", zorder=2)

    ax3.barh(y_idx + 0.17, dev_d, height=0.34, color=SLATE_2, label="开发集新增" if zh else "Dev Gain")
    ax3.barh(y_idx - 0.17, tst_d, height=0.34, color=ACCENT_TEAL, label="测试集新增" if zh else "Test Gain")

    for yi, (dd, td) in enumerate(zip(dev_d, tst_d)):
        ax3.text(dd + 0.22, yi + 0.17, f"+{dd}", fontsize=6.8, color=SLATE_1, va="center")
        td_col = SIGNAL_RED if (yi in (5, 6) and td <= 1) else ACCENT_TEAL
        td_lbl = f"+{td} (仅开发集涨)" if (zh and yi == 5) else (f"+{td} (Dev-only)" if (not zh and yi == 5) else f"+{td}")
        ax3.text(td + 0.22, yi - 0.17, td_lbl, fontsize=6.8, color=td_col, fontweight="bold", va="center")

    ax3.set_yticks(y_idx)
    ax3.set_yticklabels(labels_g, fontsize=7.2, color=INK_DARK)
    ax3.invert_yaxis()
    ax3.set_xlim(0, 14.2)
    ax3.set_xlabel("单轮新增答对题数（虚线下为 R22 后轮次）" if zh else "Newly Passed Items (below dashed line: post-R22)", fontsize=7.4, color=INK_DARK)
    clean_axes(ax3, grid_axis="x")
    ax3.legend(loc="lower right", frameon=False, fontsize=6.7)

    save_both(fig, "fig3_trajectory", zh)


# ---------------------------------------------------------------------------
# Figure 4: 14-Skill Three-Regime Fitting Diagnosis (a: Good Fit / Overfitting / Underfitting),
#           Paired A/B Drop Funnel (b), & Per-Module Net Contribution (c)
# ---------------------------------------------------------------------------
def make_fig4_transfer(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.3), dpi=300)

    ax_a = fig.add_axes([0.16, 0.10, 0.40, 0.80])
    ax_b = fig.add_axes([0.66, 0.57, 0.32, 0.33])
    ax_c = fig.add_axes([0.66, 0.10, 0.32, 0.35])

    ax_a.text(-0.34, 1.08, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.28, 1.07,
             "14 类题目的三类拟合状态诊断（拟合良好 / 表面词过拟合 / 规则欠拟合）" if zh
             else "Three Fitting Regimes Across 14 Question Types (Good Fit / Overfitting / Underfitting)",
             transform=ax_a.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    # Grouped into the 3 diagnostic regimes:
    #   Rows 0..3 (4 items): Good Fit (Dev >= 50%, Test >= 50%)
    #   Rows 4..9 (6 items): Phrasing Overfitting (Dev 50%..93.3%, large drop Delta >= 25%)
    #   Rows 10..13 (4 items): Capacity Underfitting (Dev <= 40%, both Dev and Test low)
    if zh:
        skills_data = [
            # Zone 1: Good Fit (4)
            ("写通知与请假条 (n=6)",        86.7, 100.0, "good"),
            ("常识问答 (n=6)",              66.7,  66.7, "good"),
            ("多轮：追问缺失条件 (n=8)",     50.0,  62.5, "good"),
            ("多轮：换语气改写 (n=8)",       60.0,  50.0, "good"),
            # Zone 2: Phrasing Overfitting (6)
            ("格式转换 (n=6)",              93.3,  50.0, "overfit"),
            ("朋友倾诉安慰 (n=6)",          60.0,  33.3, "overfit"),
            ("多轮：中途改主意 (n=8)",       50.0,  25.0, "overfit"),
            ("从材料里找信息 (n=6)",        53.3,  16.7, "overfit"),
            ("多轮：跨轮算总账 (n=8)",       70.0,  12.5, "overfit"),
            ("居家收纳建议 (n=6)",          53.3,   0.0, "overfit"),
            # Zone 3: Capacity Underfitting (4)
            ("多轮：遵守限制条件 (n=8)",     40.0,  37.5, "underfit"),
            ("单轮算术计算 (n=6)",          20.0,  33.3, "underfit"),
            ("多轮：代词指代 (n=8)",         30.0,  12.5, "underfit"),
            ("单轮：指出问题不明 (n=6)",     33.3,   0.0, "underfit"),
        ]
    else:
        skills_data = [
            # Zone 1: Good Fit (4)
            ("Write Notice / Leave (n=6)",   86.7, 100.0, "good"),
            ("General Knowledge (n=6)",      66.7,  66.7, "good"),
            ("Multi: Ask Missing Info (n=8)",50.0,  62.5, "good"),
            ("Multi: Tone Rewrite (n=8)",    60.0,  50.0, "good"),
            # Zone 2: Phrasing Overfitting (6)
            ("Format Conversion (n=6)",      93.3,  50.0, "overfit"),
            ("Comforting a Friend (n=6)",    60.0,  33.3, "overfit"),
            ("Multi: Change of Mind (n=8)",  50.0,  25.0, "overfit"),
            ("Extract Material Facts (n=6)", 53.3,  16.7, "overfit"),
            ("Multi: Sum Across Turns (n=8)",70.0,  12.5, "overfit"),
            ("Home Tidying Tips (n=6)",      53.3,   0.0, "overfit"),
            # Zone 3: Capacity Underfitting (4)
            ("Multi: Constraints (n=8)",     40.0,  37.5, "underfit"),
            ("Single-Turn Math (n=6)",       20.0,  33.3, "underfit"),
            ("Multi: Pronouns (n=8)",        30.0,  12.5, "underfit"),
            ("Spot Ambiguity (n=6)",         33.3,   0.0, "underfit"),
        ]

    y_pos = np.arange(len(skills_data))
    dev_vals = [x[1] for x in skills_data]
    tst_vals = [x[2] for x in skills_data]
    names    = [x[0] for x in skills_data]
    modes    = [x[3] for x in skills_data]

    # Zone background bands & dividers
    ax_a.axhspan(-0.5, 3.5, color=TEAL_PALE, alpha=0.55, zorder=0)
    ax_a.axhspan(3.5, 9.5,  color=RED_PALE,  alpha=0.40, zorder=0)
    ax_a.axhspan(9.5, 13.5, color=BG_PANEL,  alpha=0.90, zorder=0)
    ax_a.axhline(3.5, color=RULE_BORDER, lw=0.85, ls="--")
    ax_a.axhline(9.5, color=RULE_BORDER, lw=0.85, ls="--")

    if zh:
        ax_a.text(2, 1.4, "1. 拟合良好区（4类，开发与测试双高 ≥50%）\n结构固定，脱离特定词汇仍能稳定泛化",
                  fontsize=6.7, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
        ax_a.text(101, 5.8, "2. 表面词过拟合区（6类）\n开发 ≥50% 但测试骤降\n正则绑定开发集问法（Δ=−25%~−57.5%）",
                  fontsize=6.5, fontweight="bold", color=SIGNAL_RED, ha="right", va="center")
        ax_a.text(101, 11.2, "3. 规则表达欠拟合区（4类，开发集 ≤40%）\n受限于纯正则表达力，开发题尚未写透",
                  fontsize=6.6, fontweight="bold", color=SLATE_1, ha="right", va="center")
    else:
        ax_a.text(2, 1.4, "1. Good Fit (4 types; both Dev & Test >=50%)\nClear structure; generalizes across new wording",
                  fontsize=6.7, fontweight="bold", color=ACCENT_TEAL, ha="left", va="center")
        ax_a.text(101, 5.8, "2. Phrasing Overfitting (6 types)\nDev >=50% but steep Test drop\nTied to Dev phrasing (Δ=−25% to −57.5%)",
                  fontsize=6.5, fontweight="bold", color=SIGNAL_RED, ha="right", va="center")
        ax_a.text(101, 11.2, "3. Capacity Underfitting (4 types; Dev <=40%)\nLimited by regex capacity; unsolved on Dev",
                  fontsize=6.6, fontweight="bold", color=SLATE_1, ha="right", va="center")

    for yi, (dv, tv, md) in enumerate(zip(dev_vals, tst_vals, modes)):
        line_col = ACCENT_TEAL if md == "good" else (SIGNAL_RED if md == "overfit" else SLATE_3)
        ax_a.plot([tv, dv], [yi, yi], color=line_col, lw=1.9, zorder=2)
        if yi in (4, 8, 9):  # Highlight the largest overfitting drops directly
            ax_a.text((dv + tv) / 2, yi - 0.23, f"−{dv - tv:.1f}%", fontsize=6.3, fontweight="bold", color=SIGNAL_RED, ha="center", va="bottom")

    ax_a.scatter(dev_vals, y_pos, color=SLATE_2, s=38, marker="o", zorder=4, label="开发集 (n=15或20)" if zh else "Development (n=15 or 20)")
    ax_a.scatter(tst_vals, y_pos, color=ACCENT_TEAL, s=46, marker="D", zorder=5, label="独立测试集 (n=6或8)" if zh else "Held-Out Test (n=6 or 8)")
    ax_a.text(69.5, 1.0, "66.7% (同分重合)" if zh else "66.7% (Tied)", fontsize=6.5, color=INK_MUTED, ha="left", va="center")

    ax_a.set_yticks(y_pos)
    ax_a.set_yticklabels(names, fontsize=7.3, color=INK_DARK)
    ax_a.invert_yaxis()
    ax_a.set_xlim(-4, 104)
    ax_a.set_xlabel("通过率 (%)" if zh else "Pass Rate (%)", fontsize=8.0, color=INK_DARK)
    clean_axes(ax_a, grid_axis="x")
    ax_a.legend(loc="lower right", frameon=False, fontsize=7.0)

    # ---------------- Panel b (Top-Right): Paired A/B Drop Funnel ----------------
    ax_b.text(-0.24, 1.18, "b", transform=ax_b.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_b.text(-0.16, 1.17,
              "多轮题「至少对一问」与「两问全对」差距" if zh
              else "Multi-Turn Half-Pair vs. Full-Pair Pass Rate",
              transform=ax_b.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    x_splits = np.arange(3)
    partial_rates = [31/60*100, 9/24*100, 11/24*100]  # 51.7%, 37.5%, 45.8%
    strict_rates  = [29/60*100, 4/24*100,  5/24*100]  # 48.3%, 16.7%, 20.8%

    w_bar = 0.30
    ax_b.bar(x_splits - w_bar/2, partial_rates, width=w_bar, color=SLATE_3, label="至少对一问 (A或B)" if zh else ">=1 Side Passed")
    ax_b.bar(x_splits + w_bar/2, strict_rates,  width=w_bar, color=ACCENT_TEAL, label="两问全对 (A且B)" if zh else "Both A & B Passed")

    for xi, (pr, sr) in enumerate(zip(partial_rates, strict_rates)):
        ax_b.text(xi - w_bar/2, pr + 1.8, f"{pr:.1f}%", fontsize=7.1, color=INK_MID, ha="center", va="bottom")
        ax_b.text(xi + w_bar/2, sr + 1.8, f"{sr:.1f}%", fontsize=7.2, fontweight="bold", color=ACCENT_TEAL, ha="center", va="bottom")

    # Annotate the 25% gap on Test set cleanly without touching the 20.8% text label
    ax_b.plot([2 - w_bar/2, 2 + w_bar/2], [45.8, 45.8], color=SIGNAL_RED, lw=0.75, ls=":")
    ax_b.annotate("", xy=(2 + w_bar/2, 28.5), xytext=(2 + w_bar/2, 45.8),
                  arrowprops=dict(arrowstyle="->", color=SIGNAL_RED, lw=0.9))
    ax_b.text(2 + w_bar/2 + 0.06, 37.0, "-25.0%", fontsize=6.9, fontweight="bold", color=SIGNAL_RED, ha="left", va="center")
    ax_b.text(1.05, 53.5, "新问法漏判导致\n半数配对只对一问" if zh else "Unseen phrasing\ncauses 1-side misses",
              fontsize=6.8, color=SIGNAL_RED, fontweight="bold", ha="left", va="center")

    ax_b.set_xticks(x_splits)
    ax_b.set_xticklabels(["开发集 (60对)", "验证集 (24对)", "测试集 (24对)"] if zh else ["Dev (60 pairs)", "Val (24 pairs)", "Test (24 pairs)"],
                         fontsize=7.5, color=INK_DARK)
    ax_b.set_ylim(0, 68)
    ax_b.set_ylabel("占多轮组数比例 (%)" if zh else "Share of Pairs (%)", fontsize=7.6, color=INK_DARK)
    clean_axes(ax_b, grid_axis="y")
    ax_b.legend(loc="upper right", frameon=False, fontsize=6.9)

    # ---------------- Panel c (Bottom-Right): 6 Code Modules Net Contribution ----------------
    ax_c.text(-0.24, 1.16, "c", transform=ax_c.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_c.text(-0.16, 1.15,
              "6 个代码模块累计净增答对题数与通过轮次" if zh
              else "Net Dialogues Added & Accepted Rounds by Module",
              transform=ax_c.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    if zh:
        mod_names = ["追问承接", "格式拟稿", "算账推理", "默认接话", "状态提取", "常识问答"]
    else:
        mod_names = ["followup", "formatting", "reasoning", "answer_routing", "dialogue_state", "knowledge"]
    mod_gains = [30, 28, 24, 22, 18, 8]
    mod_kept  = ["7/7 轮", "7/7 轮", "6/6 轮", "6/6 轮", "4/4 轮", "2/4 轮*"] if zh else ["7/7", "7/7", "6/6", "6/6", "4/4", "2/4*"]

    my = np.arange(len(mod_names))
    bar_c = [SLATE_1 if i < 5 else SIGNAL_RED for i in range(6)]
    ax_c.barh(my, mod_gains, height=0.55, color=bar_c, alpha=0.88)

    for yi, (mg, mk) in enumerate(zip(mod_gains, mod_kept)):
        ax_c.text(mg + 0.8, yi, f"+{mg} 题 ({mk})" if zh else f"+{mg} ({mk})",
                  fontsize=7.1, color=SIGNAL_RED if yi == 5 else INK_DARK,
                  fontweight="bold" if yi == 5 else "normal", va="center")

    ax_c.set_yticks(my)
    ax_c.set_yticklabels(mod_names, fontsize=7.5, color=INK_DARK)
    ax_c.invert_yaxis()
    ax_c.set_xlim(0, 42)
    ax_c.set_xlabel("累计净增开发集通过题数（共 +130 题）" if zh else "Cumulative Net Dev Dialogues Added (+130 Total)",
                    fontsize=7.6, color=INK_DARK)
    clean_axes(ax_c, grid_axis="x")

    save_both(fig, "fig4_transfer", zh)


# ---------------------------------------------------------------------------
# Figure 5: True Visual Mechanism Diagrams (NOT a text spreadsheet!)
#   Panel a (Top-Left): Paired Question Score Competition (Example 1 vs Example 3)
#   Panel b (Top-Right): Round 6 Priority Hijack (0.92 > 0.85) vs Round 9 Fix
#   Panel c (Bottom): 4-Turn Closed-Loop Context Accumulation Timeline (live-mixed-001)
# ---------------------------------------------------------------------------
def make_fig5_cases(zh: bool = False):
    set_font(zh)
    fig = plt.figure(figsize=(12.8, 5.3), dpi=300)

    # Panel a (Top-Left): Quantitative Score Bar Comparison for Example 1 (Both Pass) vs Example 3 (Half-Pair Miss)
    ax_a = fig.add_axes([0.15, 0.54, 0.33, 0.36])
    ax_a.text(-0.42, 1.18, "a", transform=ax_a.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_a.text(-0.34, 1.17,
              "同题两问打分对比：例 1 两问全对 vs 例 3 B 问漏触发" if zh
              else "Paired Score Comparison: Example 1 (Full Pass) vs. Example 3 (B Misses)",
              transform=ax_a.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    y_cases = np.arange(4)
    case_scores = [1.00, 1.00, 1.00, 0.15]
    case_cols   = [ACCENT_TEAL, ACCENT_TEAL, SLATE_1, SIGNAL_RED]
    if zh:
        case_labels = [
            "例1-A问（满减凑够）",
            "例1-B问（未达满减）",
            "例3-A问（拼车给全条件）",
            "例3-B问（漏给路桥费）",
        ]
        case_notes = [
            "1.00 分｜sums.py 算得「实付130元」 [答对]",
            "1.00 分｜sums.py 算得「一共146元」 [答对]",
            "1.00 分｜算得「走高速每人22元」 [答对]",
            "0.15 分｜未命中追问词，跌落保底接话 [失分]",
        ]
    else:
        case_labels = [
            "Ex 1 - Question A (Meets 150)",
            "Ex 1 - Question B (Below 150)",
            "Ex 3 - Question A (All facts)",
            "Ex 3 - Question B (Missing toll)",
        ]
        case_notes = [
            "1.00 | sums.py → 'Net pay 130 RMB' [Pass]",
            "1.00 | sums.py → 'Total 146 RMB' [Pass]",
            "1.00 | followup → '22 RMB/person' [Pass]",
            "0.15 | Missed regex → fallback reply [Fail]",
        ]

    ax_a.barh(y_cases, [1.0]*4, height=0.52, color=BG_PANEL, edgecolor="none")
    ax_a.barh(y_cases, case_scores, height=0.52, color=case_cols, alpha=0.90)
    ax_a.axhline(1.5, color=RULE_BORDER, lw=0.8, ls="--")

    for yi, (sc, note) in enumerate(zip(case_scores, case_notes)):
        txt_x = 0.03 if sc >= 0.5 else sc + 0.03
        txt_col = "#FFFFFF" if sc >= 0.5 else SIGNAL_RED
        ax_a.text(txt_x, yi, note, fontsize=7.0, fontweight="bold", color=txt_col, ha="left", va="center")

    ax_a.set_yticks(y_cases)
    ax_a.set_yticklabels(case_labels, fontsize=7.5, fontweight="bold", color=INK_DARK)
    ax_a.invert_yaxis()
    ax_a.set_xlim(0, 1.05)
    ax_a.set_xticks([0.0, 0.15, 0.50, 0.85, 1.00])
    ax_a.set_xlabel("命中模块优先级得分" if zh else "Triggered Module Priority Score", fontsize=7.6, color=INK_MID)
    clean_axes(ax_a, grid_axis="x")

    # ---------------- Panel b (Top-Right): Round 6 Priority Hijack vs Round 9 Fix ----------------
    ax_b = fig.add_axes([0.62, 0.54, 0.36, 0.36])
    ax_b.text(-0.22, 1.18, "b", transform=ax_b.transAxes, fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_b.text(-0.15, 1.17,
              "例 4：第 6 轮高分误抢旧题被退回 vs 第 9 轮修复对比" if zh
              else "Example 4: Round 6 Priority Hijack (Reverted) vs. Round 9 Fix",
              transform=ax_b.transAxes, fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    x_grp = np.arange(2)
    followup_sc = [0.85, 0.85]   # Correct multi-turn module score
    know_sc     = [0.92, 0.00]   # Knowledge module score on multi-turn item containing '为什么'

    wb = 0.28
    ax_b.bar(x_grp - wb/2, followup_sc, width=wb, color=SLATE_1, label="原本正确的多轮模块 (0.85分)" if zh else "Correct Multi-Turn Module (0.85)")
    ax_b.bar(x_grp + wb/2, know_sc,     width=wb, color=SIGNAL_RED, label="常识模块在多轮题上的打分" if zh else "Knowledge Score on Multi-Turn Item")

    ax_b.axhline(0.85, color=SLATE_2, lw=0.8, ls=":")
    ax_b.text(0 - wb/2, 0.87, "0.85", fontsize=7.2, fontweight="bold", color=SLATE_1, ha="center", va="bottom")
    ax_b.text(0 + wb/2, 0.94, "0.92 (误抢答!)" if zh else "0.92 (Hijacks!)", fontsize=7.2, fontweight="bold", color=SIGNAL_RED, ha="center", va="bottom")

    ax_b.text(1 - wb/2, 0.87, "0.85 (正常胜出)" if zh else "0.85 (Wins cleanly)", fontsize=7.2, fontweight="bold", color=ACCENT_TEAL, ha="center", va="bottom")
    ax_b.text(1 + wb/2 + 0.02, 0.04, "0.00\n(不乱触发)" if zh else "0.00\n(No false trigger)",
              fontsize=6.8, color=INK_MID, ha="center", va="bottom", linespacing=1.15)

    ax_b.set_xticks(x_grp)
    ax_b.set_xticklabels(["第 6 轮（宽泛匹配「为什么」）\n误伤 6 道多轮题 → 自动撤回", "第 9 轮（改用成对概念正则）\n0 道旧题变错 → 净增 +5 题"] if zh
                         else ["Round 6 (Broad 'why' trigger)\nBroke 6 items → Auto-reverted", "Round 9 (Concept-pair regex)\n0 broken → +5 passed items"],
                         fontsize=7.3, fontweight="bold", color=INK_DARK)
    ax_b.set_ylim(0, 1.15)
    ax_b.set_ylabel("模块竞争得分" if zh else "Competing Priority Score", fontsize=7.6, color=INK_MID)
    clean_axes(ax_b, grid_axis="y")
    ax_b.legend(loc="upper right", frameon=False, fontsize=6.9)

    # ---------------- Panel c (Bottom Full Width): 4-Turn Context Accumulation Timeline ----------------
    ax_c = fig.add_axes([0.01, 0.02, 0.98, 0.39])
    ax_c.set_xlim(0, 12.8)
    ax_c.set_ylim(0, 2.2)
    ax_c.axis("off")

    ax_c.text(0.05, 2.12, "c", fontsize=12, fontweight="bold", color=INK_DARK, ha="left", va="top")
    ax_c.text(0.32, 2.10,
              "例 2：连续四轮对话（live-mixed-001）的上下文槽位累积与受控回复时间轴（45/45 全部通过）" if zh
              else "Example 2: 4-Turn Closed-Loop Conversation (live-mixed-001) Context Accumulation Timeline (45/45 Passed)",
              fontsize=8.8, fontweight="bold", color=INK_DARK, ha="left", va="top")

    if zh:
        turns_data = [
            ("第 1 轮 (T1)", "用户：「玄关台面老是堆满杂物，看着很烦。」",
             "记住条件：[场景=玄关台面杂物]",
             "程序回复 (25字)：\n「先留常用钥匙，其他杂物收进抽屉或盒子里。」", SLATE_3),
            ("第 2 轮 (T2)", "用户：「主要是两双常穿的鞋和钥匙没地方放。」",
             "累积条件：[场景=玄关] + [两双鞋、钥匙]",
             "程序回复 (25字)：\n「常穿的鞋放门口窄鞋架，钥匙挂墙上或放托盘。」", SLATE_2),
            ("第 3 轮 (T3)", "用户：「预算两百以内，还不能打孔，怎么布置？」",
             "累积条件：[鞋+钥匙] + [≤200元] + [禁打孔]",
             "程序回复 (27字)：\n「用免打孔粘钩挂钥匙，配百元内双层窄鞋架就行。」", SLATE_1),
            ("第 4 轮 (T4)", "用户：「想放个超薄鞋柜，怎么跟房东商量？」",
             "累积条件：[超薄鞋柜] + [继承：免打孔不伤墙]",
             "程序回复 (29字)：\n「跟房东说自费买个免打孔超薄鞋柜，退租带走不伤墙。」", ACCENT_TEAL),
        ]
    else:
        turns_data = [
            ("Turn 1 (T1)", "User: 'Entryway table is always cluttered.'",
             "Slots: [Topic = Entryway clutter]",
             "Bot Reply (25 chars):\n'Keep daily keys out; put other clutter in a drawer.'", SLATE_3),
            ("Turn 2 (T2)", "User: 'Mostly 2 pairs of daily shoes and keys.'",
             "Slots: [Entryway] + [2 shoes, keys]",
             "Bot Reply (25 chars):\n'Put daily shoes on a narrow rack; hang keys on a tray.'", SLATE_2),
            ("Turn 3 (T3)", "User: 'Under 200 RMB and no drilling—how to arrange?'",
             "Slots: [Shoes+Keys] + [<=200 RMB] + [No drill]",
             "Bot Reply (27 chars):\n'Use no-drill adhesive hooks + sub-100 RMB 2-tier rack.'", SLATE_1),
            ("Turn 4 (T4)", "User: 'Want a slim cabinet; how to ask the landlord?'",
             "Slots: [Slim cabinet] + [Inherits: No wall damage]",
             "Bot Reply (29 chars):\n'Offer to buy a no-drill slim cabinet and take it when moving.'", ACCENT_TEAL),
        ]

    for idx, (t_hdr, u_txt, slot_txt, b_txt, t_col) in enumerate(turns_data):
        tx = 0.08 + idx * 3.18
        tw = 2.98
        # Clean step card
        card = mpatches.FancyBboxPatch((tx, 0.08), tw, 1.74, boxstyle="round,pad=0.02,rounding_size=0.05",
                                       facecolor=BG_PANEL if idx < 3 else TEAL_PALE,
                                       edgecolor=t_col, lw=0.9 if idx < 3 else 1.2)
        ax_c.add_patch(card)
        # Top header bar of the turn card
        hdr_bar = mpatches.FancyBboxPatch((tx, 1.50), tw, 0.32, boxstyle="round,pad=0.01,rounding_size=0.04",
                                          facecolor=t_col, edgecolor="none")
        ax_c.add_patch(hdr_bar)
        ax_c.text(tx + 0.12, 1.66, t_hdr, fontsize=7.6, fontweight="bold", color="#FFFFFF", ha="left", va="center")
        ax_c.text(tx + tw - 0.10, 1.66, f"槽位 ×{idx+1}" if zh else f"{idx+1} slots", fontsize=6.9, color="#FFFFFF", ha="right", va="center")

        ax_c.text(tx + 0.10, 1.27, u_txt, fontsize=6.85, color=INK_DARK, ha="left", va="center")
        # Slot pill strip inside the card
        slot_rect = mpatches.Rectangle((tx + 0.08, 0.80), tw - 0.16, 0.30, facecolor=BG_PAPER, edgecolor=RULE_BORDER, lw=0.6)
        ax_c.add_patch(slot_rect)
        ax_c.text(tx + 0.14, 0.95, slot_txt, fontsize=6.65, fontweight="bold", color=t_col if idx > 0 else INK_MID, ha="left", va="center")

        ax_c.text(tx + 0.10, 0.43, b_txt, fontsize=6.7, color=INK_DARK, ha="left", va="center", linespacing=1.32)

        if idx < 3:
            ax_c.annotate("", xy=(tx + tw + 0.18, 0.95), xytext=(tx + tw + 0.02, 0.95),
                          arrowprops=dict(arrowstyle="-|>,head_width=0.14,head_length=0.18", lw=1.0, color=SLATE_1))

    save_both(fig, "fig5_cases", zh)


if __name__ == "__main__":
    verify_palette_w3c()
    for zh_flag in (False, True):
        make_fig1_overview(zh_flag)
        make_fig2_dataset(zh_flag)
        make_fig3_trajectory(zh_flag)
        make_fig4_transfer(zh_flag)
        make_fig5_cases(zh_flag)
    print("All 5 bilingual figures generated with 6:3:1 OKLCH + W3C hierarchy.")
