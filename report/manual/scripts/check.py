"""Check the presentation and its PDF together, including text, navigation and layout."""

import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from unicodedata import normalize
from zipfile import ZipFile

import pymupdf
from lxml import etree
from pptx import Presentation

MANUAL = Path(__file__).resolve().parents[1]
DIST = MANUAL / "dist"
NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}


def characters(text):
    return Counter("".join(normalize("NFKC", text).split()).replace("\xad", ""))


def check_text_and_placement(page, text, page_number):
    missing = characters(text) - characters(page.get_text())
    assert not missing, (page_number, "missing characters", missing)
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            if not any(span["text"].strip() for span in line["spans"]):
                continue
            span = line["spans"][0]
            baseline = span["origin"][1]
            left, _, right, _ = line["bbox"]
            # Compare ink around the baseline; font line boxes include blank leading.
            rect = pymupdf.Rect(
                left,
                baseline - 0.72 * span["size"],
                right,
                baseline + 0.08 * span["size"],
            )
            assert (page.rect + (-1, -1, 1, 1)).contains(rect), (
                page_number,
                "off page",
                span["text"],
            )
            lines.append((rect, span["text"]))
    for (one, a), (two, b) in combinations(lines, 2):
        overlap = one & two
        assert overlap.width <= 3 or overlap.height <= 1.5, (
            page_number,
            "overlap",
            a,
            b,
        )


def check_links(page, expected):
    def key(rectangle, destination):
        return (*[round(coord, 2) for coord in rectangle], destination)

    actual = Counter()
    for link in page.get_links():
        if link["kind"] == pymupdf.LINK_GOTO:
            destination = link["page"] + 1
        else:
            assert link["kind"] == pymupdf.LINK_URI, link
            destination = link["uri"]
        actual[key(link["from"], destination)] += 1
    wanted = Counter(
        key((x, y, x + w, y + h), dest) for _, x, y, w, h, dest in expected
    )
    assert actual == wanted, (page.number + 1, "link targets or rectangles differ")


def main():
    deck = DIST / "Chatbot-RSI.pptx"
    manifest = json.loads((DIST / "layout.json").read_text(encoding="utf-8"))
    with ZipFile(deck) as archive, pymupdf.open(DIST / "Chatbot-RSI.pdf") as pdf:
        assert archive.testzip() is None
        assert (
            len(pdf) == len(Presentation(deck).slides) == len(manifest["titles"]) == 29
        )
        assert [
            (title, page) for level, title, page in pdf.get_toc() if level == 2
        ] == [(title, i) for i, title in enumerate(manifest["titles"], 1)]
        assert len(pdf.get_toc()) == 34
        for i, page in enumerate(pdf, 1):
            slide = etree.fromstring(archive.read(f"ppt/slides/slide{i}.xml"))
            notes = etree.fromstring(archive.read(f"ppt/notesSlides/notesSlide{i}.xml"))
            assert notes.xpath(
                '//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]//a:t/text()', namespaces=NS
            ), (i, "missing notes")
            check_text_and_placement(
                page, "".join(slide.xpath("//a:t/text()", namespaces=NS)), i
            )
            check_links(page, [link for link in manifest["links"] if link[0] == i])
        print(
            f"Checked {len(pdf)} slides, {len(pdf.get_toc())} bookmarks and {len(manifest['links'])} links."
        )


if __name__ == "__main__":
    main()
