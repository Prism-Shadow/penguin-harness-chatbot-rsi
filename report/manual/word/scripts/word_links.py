"""Map the DOCX's page bookmarks and hyperlink labels to their printed locations."""

import re
from collections import defaultdict

import pymupdf
from docx import Document
from docx.oxml.ns import qn


def word_links(path):
    """Yield page, label, URI or destination page, and the DOCX link color."""
    document = Document(path)
    page = None
    for element in document.element.body.iter():
        if element.tag == qn("w:bookmarkStart"):
            name = element.get(qn("w:name"), "")
            if re.fullmatch(r"P[0-9]+", name):
                page = int(name[1:]) - 1
        elif element.tag == qn("w:hyperlink"):
            if page is None:
                raise ValueError("The first hyperlink precedes the first page bookmark")
            label = "".join(text.text or "" for text in element.iter(qn("w:t")))
            relationship = element.get(qn("r:id"))
            if relationship:
                destination = document.part.rels[relationship].target_ref
            else:
                anchor = element.get(qn("w:anchor"), "")
                if not re.fullmatch(r"P[0-9]+", anchor):
                    raise ValueError(
                        f"Unrecognized page bookmark for {label}: {anchor}"
                    )
                destination = int(anchor[1:]) - 1
            color = next(element.iter(qn("w:color")), None)
            value = color.get(qn("w:val")) if color is not None else None
            ink = int(value, 16) if value and value != "auto" else None
            yield page, label, destination, ink


def label_rectangles(page, label, ink):
    """Keep line-wrapped links clickable without covering the text between lines."""
    characters = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for char in span["chars"]:
                    if not char["c"].isspace():
                        characters.append(
                            (
                                char["c"],
                                round(char["origin"][1], 1),
                                char["bbox"],
                                span["color"],
                            )
                        )
    text = "".join(char for char, _, _, _ in characters)
    needle = "".join(label.split())
    matches = list(re.finditer(re.escape(needle), text))
    # A label can also occur in ordinary body text on the same page.
    if len(matches) > 1 and ink is not None:
        matches = [
            m
            for m in matches
            if all(item[3] == ink for item in characters[m.start() : m.end()])
        ]
    if len(matches) != 1:
        raise ValueError(
            f"Page {page.number + 1}: expected one printed label {label!r}, found {len(matches)}"
        )
    rects = defaultdict(pymupdf.Rect)
    start, end = matches[0].span()
    for _, line, bounds, _ in characters[start:end]:
        rects[line] |= pymupdf.Rect(bounds)
    return list(rects.values())
