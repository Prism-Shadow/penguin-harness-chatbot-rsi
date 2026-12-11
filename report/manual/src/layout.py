"""Editable PowerPoint layouts for the Chinese Chatbot-RSI deck. Coordinates are in points."""

import io
import json
from pathlib import Path

import pymupdf
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

MANUAL = Path(__file__).resolve().parents[1]
REPO = MANUAL.parents[1]
ASSETS = MANUAL / "assets"
REPOSITORY_URL = "https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi"
EVIDENCE_REVISION = "c8338cb0e9b442ef370f19f5bdd303619480fcaff7f906caffb561063aca0d13"

INK = "17151D"
SECONDARY = "565461"
VIOLET = "5A45D6"
VIOLET_DARK = "3F2CA2"
TINT = "F2EFFB"
BORDER = "DAD5E9"
WHITE = "FFFFFF"
CODE_BACKGROUND = "201D2C"
LAVENDER = "D2C5FF"
SANS = "Noto Sans CJK SC"
MONO = "JetBrains Mono"


def link(path="README.md"):
    if path == "":
        return REPOSITORY_URL
    return (
        REPOSITORY_URL
        + ("/tree/" if (REPO / path).is_dir() else "/blob/")
        + EVIDENCE_REVISION
        + "/"
        + path
    )


def color(v):
    return RGBColor.from_string(v)


def style_run(run, size, c, bold, font):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color(c)
    rp = run._r.get_or_add_rPr()
    ea = OxmlElement("a:ea")
    ea.set("typeface", SANS)
    rp.append(ea)
    rp.set("lang", "zh-CN" if font == SANS else "en-US")


class Deck:
    def __init__(self):
        self.presentation = Presentation()
        self.presentation.slide_width = Pt(960)
        self.presentation.slide_height = Pt(540)
        self.presentation.core_properties.title = "Chatbot-RSI"
        self.presentation.core_properties.subject = "让 AI 写一个能离线聊天的机器人"
        self.presentation.core_properties.author = "PrismShadow"
        self.presentation.core_properties.keywords = (
            "PenguinHarness, Chatbot-RSI, Python"
        )
        self.pages = []
        self.titles = []
        self.actions = []

    def shape(self, x, y, w, h, fill=None, stroke=None, lw=1, rounding=False):
        s = self.slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE if rounding else MSO_SHAPE.RECTANGLE,
            *map(Pt, (x, y, w, h)),
        )
        s.shadow.inherit = False
        if fill:
            s.fill.solid()
            s.fill.fore_color.rgb = color(fill)
        else:
            s.fill.background()
        if stroke:
            s.line.color.rgb = color(stroke)
            s.line.width = Pt(lw)
        else:
            s.line.fill.background()
        if rounding:
            s.adjustments[0] = 0.065
        return s

    def rule(self, x, y, w):
        self.shape(x, y, w, 0.85, BORDER)

    def text(
        self,
        x,
        y,
        w,
        h,
        text,
        size=17,
        c=INK,
        bold=False,
        font=SANS,
        align="left",
        line=1.22,
        name="",
    ):
        box = self.slide.shapes.add_textbox(*map(Pt, (x, y, w, h)))
        box.name = name or text[:30]
        t = box.text_frame
        t.clear()
        t.margin_left = t.margin_right = t.margin_top = t.margin_bottom = 0
        t.word_wrap = True
        t.auto_size = MSO_AUTO_SIZE.NONE
        t.vertical_anchor = MSO_ANCHOR.TOP
        for j, row in enumerate(text.split("\n")):
            p = t.paragraphs[0] if j == 0 else t.add_paragraph()
            p.space_before = p.space_after = Pt(0)
            p.line_spacing = Pt(size * line)
            p.alignment = {
                "left": PP_ALIGN.LEFT,
                "center": PP_ALIGN.CENTER,
                "right": PP_ALIGN.RIGHT,
            }[align]
            r = p.add_run()
            r.text = row
            style_run(r, size, c, bold, font)
        return box

    def picture(self, path, x, y, w, h):
        with Image.open(path) as image:
            iw, ih = image.size
        ratio = min(w / iw, h / ih)
        dw = ratio * iw
        dh = ratio * ih
        if hasattr(path, "seek"):
            path.seek(0)
        return self.slide.shapes.add_picture(
            str(path) if isinstance(path, Path) else path,
            Pt(x + (w - dw) / 2),
            Pt(y + (h - dh) / 2),
            Pt(dw),
            Pt(dh),
        )

    def screenshot(self, key, x, y, w, h):
        self.shape(x, y, w, h, TINT)
        return self.picture(ASSETS / (key + ".png"), x + 6, y + 6, w - 12, h - 12)

    def report_figure(self, path, x, y, w, h, clip=None):
        with pymupdf.open(REPO / path) as figure:
            pixmap = figure[0].get_pixmap(
                matrix=pymupdf.Matrix(2.3, 2.3), clip=clip, alpha=False
            )
        b = io.BytesIO(pixmap.tobytes("png"))
        return self.picture(b, x, y, w, h)

    def add_link(self, obj, x, y, w, h, dest):
        self.actions.append((len(self.pages), x, y, w, h, dest, obj))
        if isinstance(dest, str):
            obj.click_action.hyperlink.address = dest

    def link_text(self, x, y, w, h, text, dest, size=15):
        b = self.text(x, y, w, h, text, size, VIOLET, True)
        self.add_link(b, x, y, w, h, dest)

    def source(self, path, desc="查看仓库说明", url=None):
        self.link_text(48, 505, 690, 20, desc + "  ↗", url or link(path), 10.8)

    def note(self, s, refs=()):
        self.slide.notes_slide.notes_text_frame.text = s + (
            "\n\n资料\n"
            + "\n".join(v if v.startswith("https://") else link(v) for v in refs)
            if refs
            else ""
        )

    def page(self, title, chapter, subtitle=None, cover=False):
        self.slide = self.presentation.slides.add_slide(
            self.presentation.slide_layouts[6]
        )
        self.pages.append(self.slide)
        self.titles.append(title)
        self.picture(ASSETS / "prismshadow-violet.png", 48, 15, 114, 26)
        self.text(330, 21, 300, 19, chapter, 11.6, VIOLET, True, align="center")
        if not cover:
            self.text(
                858,
                21,
                54,
                18,
                str(len(self.pages)).zfill(2),
                12,
                SECONDARY,
                align="right",
            )
        if not cover:
            self.text(47, 60, 868, 53, title, 31, INK, True, line=1.2)
            if subtitle:
                self.text(48, 115, 866, 37, subtitle, 15.5, SECONDARY)

    def panel(self, x, y, w, h, label, title, body, note_text=None):
        self.shape(x, y, w, h, WHITE, BORDER, 1, True)
        self.text(x + 19, y + 15, w - 38, 23, label, 12, VIOLET, True)
        self.text(x + 19, y + 47, w - 38, 55, title, 22, INK, True)
        self.text(x + 19, y + 110, w - 38, h - 125 - (44 if note_text else 0), body, 16)
        if note_text:
            self.shape(x + 14, y + h - 60, w - 28, 47, TINT)
            self.text(
                x + 23, y + h - 49, w - 46, 35, note_text, 13.5, VIOLET_DARK, True
            )

    def steps(self, x, y, w, items, gap=49, sz=16):
        for j, item in enumerate(items):
            self.text(x, y + j * gap, 24, 25, str(j + 1) + ".", 13, VIOLET, True)
            self.text(x + 26, y + j * gap, w - 26, gap - 3, item, sz)

    def hint(self, x, y, w, h, cap, body, sz=15):
        self.shape(x, y, w, h, TINT)
        self.shape(x, y, 2.4, h, VIOLET)
        self.text(x + 13, y + 9, w - 26, 19, cap, 11.7, VIOLET, True)
        self.text(x + 13, y + 33, w - 26, h - 37, body, sz)

    def code(self, x, y, w, h, cap, rows, sz=13.5, lh=22):
        self.shape(x, y, w, h, CODE_BACKGROUND)
        self.text(x + 16, y + 11, w - 32, 21, cap, 11.4, LAVENDER, True)
        rule_y = y + 41
        for j, r in enumerate(rows):
            self.text(
                x + 16,
                rule_y + j * lh,
                w - 32,
                lh + 1,
                r,
                sz,
                "D1C3FF" if r.startswith(("$", ">")) else "EDEAF5",
                False,
                MONO,
                line=1.18,
            )

    def table(self, x, y, widths, rows, heights=None, sz=15, head=13):
        yy = y
        for j, row in enumerate(rows):
            hh = heights[j] if heights else 42
            xx = x
            for k, (ww, val) in enumerate(zip(widths, row)):
                self.shape(
                    xx,
                    yy,
                    ww,
                    hh,
                    CODE_BACKGROUND if j == 0 else TINT if j % 2 == 1 else WHITE,
                )
                self.text(
                    xx + 10,
                    yy + (hh - (head if j == 0 else sz) * 1.38) / 2,
                    ww - 20,
                    hh - 5,
                    str(val),
                    head if j == 0 else sz,
                    WHITE if j == 0 else VIOLET_DARK if k == 0 else INK,
                    j == 0 or k == 0,
                )
                xx += ww
            self.rule(x, yy + hh, sum(widths))
            yy += hh

    def strip(self, x, y, w, h, s, sz=16):
        self.shape(x, y, w, h, TINT)
        self.text(x + 12, y + 8, w - 24, h - 9, s, sz, VIOLET_DARK, True)

    def label_text(self, x, y, w, heading, body, sz=16, h=68):
        self.text(x, y, w, 26, heading, 16, INK, True)
        self.text(x, y + 31, w, h, body, sz, SECONDARY)

    def navigation(self, x, y, w, h, word, target):
        b = self.text(x, y, w, h, word, 16, VIOLET_DARK, True)
        self.add_link(b, x, y, w, h, target)

    def command_slide(
        self, title, subhead, rows, desc, tip, src, cap="终端命令", size=13.5
    ):
        self.page(title, "路径 B · 命令行", subhead)
        self.code(48, 158, 573, 322, cap, rows, size, 23)
        self.text(646, 161, 260, 21, "操作", 12, VIOLET, True)
        self.steps(646, 192, 263, desc, 67, 15.5)
        self.hint(646, 379, 266, 101, "核对", tip, 14.1)
        self.source(src)

    def development_chart(self, x, y, w, h):
        rows = json.loads((REPO / "report/trajectory_full.json").read_text())
        xp = lambda i: x + 44 + i * (w - 72) / (len(rows) - 1)
        yp = lambda a: y + 20 + (h - 70) * (1 - a / 150)

        def ln(x1, y1, x2, y2, c, sz):
            s = self.slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2)
            )
            s.line.color.rgb = color(c)
            s.line.width = Pt(sz)
            s.shadow.inherit = False

        for a in [0, 50, 100, 150]:
            ln(x + 42, yp(a), x + w - 25, yp(a), BORDER, 0.7)
            self.text(x, yp(a) - 8, 32, 18, str(a), 10, SECONDARY, align="right")
        for j in range(1, len(rows)):
            ln(
                xp(j - 1),
                yp(rows[j - 1]["dev_passed"]),
                xp(j),
                yp(rows[j]["dev_passed"]),
                VIOLET,
                2.7,
            )
        for j in [
            0,
            next(n for n, v in enumerate(rows) if v["label"] == "R22"),
            len(rows) - 1,
        ]:
            xx = xp(j)
            yy = yp(rows[j]["dev_passed"])
            self.shape(xx - 2.6, yy - 2.6, 5.2, 5.2, VIOLET_DARK)
            self.text(
                xx - 20,
                y + h - 36,
                40,
                19,
                rows[j]["label"],
                10.5,
                SECONDARY,
                align="center",
            )
        self.text(
            x + 36,
            y - 8,
            w - 48,
            18,
            "240 道练习题，机器人每轮答对了多少道？",
            12,
            VIOLET_DARK,
            True,
        )

    def save(self, output):
        output.mkdir(parents=True, exist_ok=True)
        for _, _, _, _, _, destination, shape in self.actions:
            if isinstance(destination, int):
                shape.click_action.target_slide = self.pages[destination - 1]
        self.presentation.save(output / "Chatbot-RSI.pptx")
        manifest = {"titles": self.titles, "links": [item[:6] for item in self.actions]}
        (output / "layout.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
