"""Word page layout, native styles, numbering, references and illustrations."""

import re
from copy import deepcopy
from io import BytesIO
from pathlib import Path

import pymupdf
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from PIL import Image

MANUAL = Path(__file__).resolve().parents[2]
ASSETS = MANUAL / "assets"
WORD_ASSETS = MANUAL / "word" / "assets"
FIGURES = MANUAL.parent / "figures"
REPO = "https://github.com/Prism-Shadow/penguin-harness-chatbot-rsi"
BLOB = REPO + "/blob/main/"
TREE = REPO + "/tree/main/"
PURPLE = "354E69"
INK = "202933"
MUTED = "556370"
LIGHT = "F2F5F7"
EDGE = "D9E0E5"


def word_element(tag, **attrs):
    e = OxmlElement("w:" + tag)
    for k, v in attrs.items():
        e.set(qn("w:" + k), str(v))
    return e


def color(s):
    return RGBColor.from_string(s)


def font_family(obj, ascii="Noto Sans CJK SC", east="Noto Sans CJK SC"):
    obj.font.name = ascii
    fonts = obj._element.get_or_add_rPr().rFonts
    fonts.set(qn("w:eastAsia"), east)
    for key in ["asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"]:
        fonts.attrib.pop(qn("w:" + key), None)


def apply_numbering(par, nid, level=0):
    pr = par._p.get_or_add_pPr().get_or_add_numPr()
    pr.get_or_add_ilvl().val = level
    pr.get_or_add_numId().val = nid
    return par


def border(p, where, shade):
    b = word_element("pBdr")
    b.append(word_element(where, val="single", sz=6, space=4, color=shade))
    p._p.get_or_add_pPr().append(b)


def link(p, txt, url=None, anchor=None):
    h = OxmlElement("w:hyperlink")
    if url:
        h.set(qn("r:id"), p.part.relate_to(url, RT.HYPERLINK, is_external=True))
    else:
        h.set(qn("w:anchor"), anchor)
    r = OxmlElement("w:r")
    pr = word_element("rPr")
    pr.append(word_element("color", val=PURPLE))
    pr.append(word_element("u", val="single"))
    r.append(pr)
    t = word_element("t")
    t.text = txt
    r.append(t)
    h.append(r)
    p._p.append(h)


def field(p, code):
    e = word_element("fldSimple", instr=code)
    r = word_element("r")
    t = word_element("t")
    t.text = "1"
    r.append(t)
    e.append(r)
    p._p.append(e)


def page_bookmark(p, n):
    start = word_element("bookmarkStart", id=n, name=f"P{n:02d}")
    p._p.insert(1 if p._p.pPr is not None else 0, start)
    p._p.append(word_element("bookmarkEnd", id=n))


def cell_format(cell, bg=None, mar=85):
    pr = cell._tc.get_or_add_tcPr()
    if bg:
        pr.append(word_element("shd", fill=bg, val="clear"))
    m = word_element("tcMar")
    for name, v in [("top", mar), ("bottom", mar), ("left", 90), ("right", 90)]:
        m.append(word_element(name, w=v, type="dxa"))
    pr.append(m)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


class Manual:
    def __init__(self):
        self.document = Document()
        self.section = self.document.sections[0]
        self.section.page_width = Mm(176)
        self.section.page_height = Mm(250)
        self.section.left_margin = Mm(16)
        self.section.right_margin = Mm(16)
        self.section.top_margin = Mm(18)
        self.section.bottom_margin = Mm(17)
        self.section.different_first_page_header_footer = True
        self.section.header_distance = Mm(8)
        self.section.footer_distance = Mm(8)
        self.style("Normal", 11, after=6, line=1.34)
        self.style("Heading 1", 19, bold=True, after=8, line=1.18)
        self.style("Heading 2", 16, bold=True, before=2, after=7, line=1.18)
        self.style("Heading 3", 14, bold=True, after=8, line=1.2)
        self.style("Manual subhead", 12, INK, True, before=8, after=3, line=1.2)
        self.style("Manual list", 11, after=4, line=1.28)
        self.style("Manual contents", 10.5, after=2, line=1.25)
        self.style("Small note", 9, MUTED, before=3, after=5, line=1.22)
        self.style("Deck", 11, INK, after=7, line=1.34)
        self.style("Kicker", 9.4, PURPLE, True, after=3)
        self.style("Cell body", 10.1, after=0, line=1.23)
        self.style("Command", 8.3, INK, after=0, line=1.2, ascii="DejaVu Sans Mono")
        self.style("Quote prompt", 10.6, after=0, line=1.3)
        self.style("Figure caption", 9, MUTED, before=2, after=6, line=1.18)
        self.style("Folio", 8.5, MUTED, after=0, line=1)
        self.style("Cover title", 25, INK, True, after=6, line=1.2)
        self.style("Cover subtitle", 14, MUTED, after=24, line=1.3)
        self.style("Cover intro", 12, after=9, line=1.42)
        self.style("Cover eyebrow", 11, PURPLE, True, after=11, line=1.2)
        for lvl in range(3):
            st = self.document.styles["Heading " + str(lvl + 1)]
            st.paragraph_format.keep_with_next = True
            st.paragraph_format.keep_together = True
            pr = st._element.get_or_add_pPr()
            for key in ("w:outlineLvl", "w:contextualSpacing"):
                for elem in pr.findall(qn(key)):
                    pr.remove(elem)
            pr.append(word_element("outlineLvl", val=lvl))
        self.document.styles["Manual subhead"].paragraph_format.keep_with_next = True
        self.numbering = self.document.part.numbering_part.element
        self.heading_numbering = self.list_instance(
            self.definition(
                [
                    ("decimal", "%1", 460, 460, "Heading1"),
                    ("decimal", "%1.%2", 710, 710, "Heading2"),
                    ("decimal", "%1.%2.%3", 1100, 1100, "Heading3"),
                ]
            )
        )
        self.step_numbering = self.definition([("decimal", "%1.", 400, 400, None)])
        self.bullet_numbering = self.list_instance(
            self.definition([("bullet", "•", 350, 350, None)])
        )
        hp = self.section.header.paragraphs[0]
        hp.style = "Folio"
        hp.paragraph_format.tab_stops.add_tab_stop(Mm(144), WD_ALIGN_PARAGRAPH.RIGHT)
        hp.add_run("PenguinHarness     /     实验手册")
        hp.add_run("\tChatbot-RSI")
        border(hp, "bottom", EDGE)
        fp = self.section.footer.paragraphs[0]
        fp.style = "Folio"
        fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        fp.add_run("Chatbot-RSI\u3000·\u3000")
        field(fp, "PAGE")

    def style(
        self,
        name,
        sz,
        fg=INK,
        bold=False,
        before=0,
        after=0,
        line=1.2,
        ascii="Noto Sans CJK SC",
        east="Noto Sans CJK SC",
    ):
        st = (
            self.document.styles[name]
            if name in self.document.styles
            else self.document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        )
        font_family(st, ascii, east)
        st.font.size = Pt(sz)
        st.font.color.rgb = color(fg)
        st.font.bold = bold
        st.element.get_or_add_pPr().append(word_element("wordWrap", val="1"))
        pf = st.paragraph_format
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        pf.line_spacing = line
        pf.widow_control = True
        return st

    def definition(self, formats):
        existing = [
            int(x.get(qn("w:abstractNumId")))
            for x in self.numbering.findall(qn("w:abstractNum"))
        ]
        aid = max(existing, default=-1) + 1
        abstract = word_element("abstractNum", abstractNumId=aid)
        abstract.append(
            word_element(
                "multiLevelType",
                val="multilevel" if len(formats) > 1 else "singleLevel",
            )
        )
        for k, (fmt, pattern, start, hang, st) in enumerate(formats):
            lv = word_element("lvl", ilvl=k)
            lv.append(word_element("start", val="1"))
            lv.append(word_element("numFmt", val=fmt))
            if st:
                lv.append(word_element("pStyle", val=st))
            lv.append(word_element("suff", val="tab"))
            lv.append(word_element("lvlText", val=pattern))
            lv.append(word_element("lvlJc", val="left"))
            ppr = word_element("pPr")
            tabs = word_element("tabs")
            tabs.append(word_element("tab", val="num", pos=start))
            ppr.append(tabs)
            ppr.append(word_element("ind", left=start, hanging=hang))
            lv.append(ppr)
            rpr = word_element("rPr")
            rpr.append(
                word_element(
                    "rFonts",
                    ascii="Noto Sans CJK SC",
                    hAnsi="Noto Sans CJK SC",
                    eastAsia="Noto Sans CJK SC",
                    cs="Noto Sans CJK SC",
                )
            )
            lv.append(rpr)
            abstract.append(lv)
        nums = self.numbering.findall(qn("w:num"))
        if nums:
            nums[0].addprevious(abstract)
        else:
            self.numbering.append(abstract)
        return aid

    def list_instance(self, aid, restart=False):
        ids = [int(x.get(qn("w:numId"))) for x in self.numbering.findall(qn("w:num"))]
        nid = max(ids, default=0) + 1
        nu = word_element("num", numId=nid)
        nu.append(word_element("abstractNumId", val=aid))
        if restart:
            ov = word_element("lvlOverride", ilvl=0)
            ov.append(word_element("startOverride", val=1))
            nu.append(ov)
        self.numbering.append(nu)
        return nid

    def bullet(self, text, title=None):
        par = apply_numbering(
            self.document.add_paragraph(style="Manual list"), self.bullet_numbering
        )
        if title:
            r = par.add_run(title + "\u3000")
            r.bold = True
        par.add_run(text)
        return par

    def paragraph(self, txt="", s="Normal"):
        return self.document.add_paragraph(txt, s)

    def heading(self, txt):
        return self.paragraph(txt, "Manual subhead")

    def note(self, txt):
        return self.paragraph(txt, "Small note")

    def step(self, title, body):
        a = apply_numbering(self.paragraph("", "Manual list"), self.current_steps)
        r = a.add_run(title + "\u3000")
        r.bold = True
        a.add_run(body)

    def links(self, *args):
        external = [
            (label, target) for label, target in args if isinstance(target, str)
        ]
        if not external:
            return
        a = self.paragraph("", "Small note")
        for i, (label, target) in enumerate(external):
            if i:
                a.add_run("\u3000·\u3000")
            link(a, label, url=target)

    def new_table(self, n, widths):
        t = self.document.add_table(rows=0, cols=n)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for c, w in zip(t.columns, widths):
            c.width = Mm(w)
        return t

    def table(self, headers, rows, widths):
        t = self.new_table(len(headers), widths)
        for i, row in enumerate([headers] + rows):
            cells = t.add_row().cells
            t.rows[-1]._tr.get_or_add_trPr().append(word_element("cantSplit"))
            for j, (v, c) in enumerate(zip(row, cells)):
                c.width = Mm(widths[j])
                cell_format(
                    c,
                    "EBEFF1" if i == 0 else "FFFFFF",
                    55 if headers[0] in ("编码助手", "里程碑") else 85,
                )
                edges = word_element("tcBorders")
                edges.append(
                    word_element(
                        "bottom",
                        val="single",
                        sz=4,
                        color="CDD4DA" if i == 0 else "DFE4E8",
                    )
                )
                c._tc.get_or_add_tcPr().append(edges)
                a = c.paragraphs[0]
                a.style = "Cell body"
                r = a.add_run(v)
                if i == 0:
                    r.font.color.rgb = color(INK)
                    r.bold = True
        return t

    def box(self, label, txt, code=False):
        t = self.new_table(1, [144])
        c = t.add_row().cells[0]
        c.width = Mm(144)
        cell_format(c, "F3F5F6" if code else LIGHT, 100)
        a = c.paragraphs[0]
        a.style = "Kicker"
        a.paragraph_format.space_after = Pt(3)
        a.add_run(label)
        a = c.add_paragraph(style="Command" if code else "Quote prompt")
        a.add_run(txt)

    def command(self, txt, label="终端命令"):
        self.box(label, txt, True)

    def page(self, n, title, summary=""):
        self.current_steps = self.list_instance(self.step_numbering, restart=True)
        if n == 1:
            a = self.paragraph(
                "PenguinHarness\u3000/\u3000Chatbot-RSI 实验手册", "Cover eyebrow"
            )
            a.paragraph_format.space_before = Mm(36)
            page_bookmark(a, 1)
            self.paragraph(title, "Cover title")
        else:
            new = self.document.add_paragraph()
            new.paragraph_format.space_after = Pt(0)
            new.paragraph_format.space_before = Pt(0)
            new.paragraph_format.line_spacing = Pt(1)
            r = new.add_run()
            r.font.size = Pt(1)
            r.add_break(WD_BREAK.PAGE)
            main = {
                2: "实验背景",
                4: "三套题分别用来做什么？",
                5: "复现实验",
                27: "最终版在 96 道测试题里答对 34 道",
                28: "常见问题排查",
                29: "实验资源与业务扩展",
            }
            if n in main:
                a = apply_numbering(
                    self.paragraph(main[n], "Heading 1"), self.heading_numbering
                )
                page_bookmark(a, n)
            if title:
                lvl = 1 if n in [2, 3, 5, 6, 7, 20] else 2
                a = apply_numbering(
                    self.paragraph(title, "Heading " + str(lvl + 1)),
                    self.heading_numbering,
                    lvl,
                )
                if n not in main:
                    page_bookmark(a, n)
        if summary:
            self.paragraph(summary, "Cover subtitle" if n == 1 else "Deck")

    def picture(self, path, caption, h=56, crop=None):
        if path.suffix == ".pdf":
            with pymupdf.open(path) as figure:
                raster = figure[0].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                image = Image.frombytes(
                    "RGB", (raster.width, raster.height), raster.samples
                )
        else:
            with Image.open(path) as source:
                image = source.convert("RGB")
        if crop:
            image = image.crop(crop)
        stream = BytesIO()
        image.save(stream, format="PNG")
        stream.seek(0)
        width = min(143, h * image.width / image.height)
        par = self.paragraph()
        par.paragraph_format.space_after = Pt(1)
        par.paragraph_format.keep_with_next = True
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        shape = par.add_run().add_picture(stream, width=Mm(width))
        shape._inline.docPr.set("descr", caption)
        cp = self.paragraph(caption, "Figure caption")
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def reference(self, label, path):
        self.links((label, BLOB + path))

    def jump(self, text, target):
        par = self.paragraph("", "Small note")
        link(par, text, anchor=f"P{target:02d}")

    def save(self, output):
        stylemap = {st.style_id: st for st in self.document.styles}
        parts = [
            self.document.element.body,
            self.section.header._element,
            self.section.footer._element,
        ]
        for root in parts:
            for par in root.xpath(".//w:p"):
                pp = par.get_or_add_pPr()
                name = pp.find(qn("w:pStyle"))
                st = stylemap.get(
                    name.get(qn("w:val")) if name is not None else "Normal",
                    self.document.styles["Normal"],
                )
                sr = st.element.find(qn("w:rPr"))
                if sr is None:
                    continue
                for t in par.xpath(".//w:t"):
                    if (
                        t.text
                        and name is not None
                        and (name.get(qn("w:val")) not in ["Command", "Quoteprompt"])
                    ):
                        t.text = re.sub("(?<=\\d) (?=(?:GB|MB)\\b)", "\xa0", t.text)
                for run in par.xpath(".//w:r"):
                    rpr = run.get_or_add_rPr()
                    for prop in sr:
                        if prop.tag not in [
                            qn("w:rFonts"),
                            qn("w:b"),
                            qn("w:color"),
                            qn("w:sz"),
                        ]:
                            continue
                        if rpr.find(prop.tag) is None:
                            rpr.append(deepcopy(prop))
                    for prop in rpr.findall(qn("w:color")):
                        for key in ["themeColor", "themeShade", "themeTint"]:
                            prop.attrib.pop(qn("w:" + key), None)
        for lang in self.document.styles._element.xpath(".//w:lang"):
            lang.set(qn("w:val"), "en-US")
            lang.set(qn("w:eastAsia"), "zh-CN")
        self.document.core_properties.title = "让 AI 写一个能离线聊天的机器人"
        self.document.core_properties.subject = "PenguinHarness · Chatbot-RSI 实验手册"
        self.document.core_properties.author = "PenguinHarness 实验手册"
        self.document.core_properties._element.find(qn("dc:description")).text = None
        output.parent.mkdir(parents=True, exist_ok=True)
        self.document.save(output)
