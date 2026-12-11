"""Export the deck and reconnect its clickable shapes to pages and source URLs."""

import argparse
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf
from office_pdf import export_pdf

DIST = Path(__file__).resolve().parents[1] / "dist"
CHAPTERS = {
    1: "实验设计",
    5: "实验准备",
    7: "路径 A · 桌面端",
    20: "路径 B · 命令行",
    27: "结果与资源",
}


def publish_pdf(raw_pdf, manifest, target):
    with pymupdf.open(raw_pdf) as document:
        if len(document) != len(manifest["titles"]):
            raise ValueError("Exported page count differs from the PowerPoint")
        bookmarks = []
        for number, title in enumerate(manifest["titles"], 1):
            page = document[number - 1]
            for link in page.get_links():
                page.delete_link(link)
            if number in CHAPTERS:
                bookmarks.append([1, CHAPTERS[number], number])
            bookmarks.append([2, title, number])
        document.set_toc(bookmarks)
        for number, x, y, width, height, destination in manifest["links"]:
            annotation = {"from": pymupdf.Rect(x, y, x + width, y + height)}
            if isinstance(destination, int):
                annotation.update(
                    kind=pymupdf.LINK_GOTO, page=destination - 1, to=pymupdf.Point(0, 0)
                )
            else:
                annotation.update(kind=pymupdf.LINK_URI, uri=destination)
            document[number - 1].insert_link(annotation)
        document.set_metadata(
            {
                "title": "Chatbot-RSI",
                "author": "PrismShadow",
                "subject": "让 AI 写一个能离线聊天的机器人",
            }
        )
        document.save(target, garbage=4, deflate=True, use_objstms=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--office", default="soffice", help="LibreOffice executable")
    parser.add_argument(
        "--preview", action="store_true", help="Also render one PNG per PDF page"
    )
    args = parser.parse_args()
    office = shutil.which(args.office)
    if not office:
        parser.error(f"LibreOffice executable not found: {args.office}")
    manifest = json.loads((DIST / "layout.json").read_text(encoding="utf-8"))
    with TemporaryDirectory(dir=DIST) as directory:
        scratch = Path(directory)
        raw_pdf = scratch / "raw.pdf"
        export_pdf(
            office,
            DIST / "Chatbot-RSI.pptx",
            raw_pdf,
            scratch / "profile",
            os.environ.copy(),
        )
        rebuilt = scratch / "Chatbot-RSI.pdf"
        publish_pdf(raw_pdf, manifest, rebuilt)
        rebuilt.replace(DIST / rebuilt.name)
    if args.preview:
        with pymupdf.open(DIST / "Chatbot-RSI.pdf") as document:
            for index, page in enumerate(document, 1):
                page.get_pixmap(dpi=96).save(DIST / f"slide-{index:02d}.png")


if __name__ == "__main__":
    main()
