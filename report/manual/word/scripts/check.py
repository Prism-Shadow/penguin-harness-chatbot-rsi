"""Verify the Word package, linked PDF, page structure and printed shell examples."""

import subprocess
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import pymupdf
from docx import Document
from lxml import etree
from word_links import label_rectangles, word_links

MANUAL = Path(__file__).resolve().parents[2]
DOCX = MANUAL / "dist/Chatbot-RSI-Lab-Manual.docx"


def check_examples(document):
    blocks = [
        paragraph.text
        for table in document.tables
        for row in table.rows
        for cell in row.cells
        for paragraph in cell.paragraphs
        if paragraph.style.name == "Command" and not paragraph.text.startswith("{ ")
    ]
    for block in blocks:
        subprocess.run(["bash", "-n"], input=block, text=True, check=True)
    return len(blocks)


def verify_links(pdf):
    # Coordinates are in PDF points. The annotation format rounds their values.
    def key(page, dest, rect):
        return (page, dest, *(round(value, 2) for value in rect))

    expected = Counter()
    for number, label, dest, ink in word_links(DOCX):
        for rect in label_rectangles(pdf[number], label, ink):
            expected[key(number, dest, rect)] += 1
    actual = Counter()
    for number, page in enumerate(pdf):
        for link in page.get_links():
            if link["kind"] == pymupdf.LINK_URI:
                dest = link["uri"]
            else:
                assert link["kind"] == pymupdf.LINK_GOTO, (number + 1, link)
                dest = link["page"]
            actual[key(number, dest, link["from"])] += 1
    assert actual == expected, (actual - expected, expected - actual)
    return sum(actual.values())


def main():
    with ZipFile(DOCX) as package:
        assert package.testzip() is None
        for name in package.namelist():
            if name.endswith((".xml", ".rels")):
                etree.fromstring(package.read(name))
    document = Document(DOCX)
    headings = Counter(
        p.style.name for p in document.paragraphs if p.style.name.startswith("Heading ")
    )
    assert headings == {"Heading 1": 6, "Heading 2": 6, "Heading 3": 18}
    assert len(document.inline_shapes) == 9
    blocks = check_examples(document)
    with pymupdf.open(DOCX.with_suffix(".pdf")) as pdf:
        assert len(pdf) == 29
        assert len(pdf.get_toc()) == sum(headings.values())
        for page in pdf:
            text = page.get_text()
            assert len(text.strip()) > 100, page.number + 1
            for block in page.get_text("blocks"):
                assert (page.rect + (-1, -1, 1, 1)).contains(pymupdf.Rect(block[:4])), (
                    page.number + 1
                )
        links = verify_links(pdf)
        print(
            f"Checked {len(pdf)} manual pages, {len(pdf.get_toc())} bookmarks, {links} links and {blocks} Bash blocks."
        )


if __name__ == "__main__":
    main()
