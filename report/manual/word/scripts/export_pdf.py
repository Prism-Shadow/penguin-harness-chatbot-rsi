"""Print the Word manual and restore its source references and page jumps."""

import argparse
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf
from word_links import label_rectangles, word_links

DIST = Path(__file__).resolve().parents[2] / "dist"
DOCX = DIST / "Chatbot-RSI-Lab-Manual.docx"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--office", default="soffice", help="LibreOffice executable")
    parser.add_argument(
        "--preview", action="store_true", help="Also render one PNG per page"
    )
    args = parser.parse_args()
    office = shutil.which(args.office)
    if not office:
        parser.error(f"LibreOffice executable not found: {args.office}")

    with TemporaryDirectory(dir=DIST) as directory:
        scratch = Path(directory)
        profile = (scratch / "profile").as_uri()
        subprocess.run(
            [
                office,
                f"-env:UserInstallation={profile}",
                "--headless",
                "--convert-to",
                "pdf:writer_pdf_Export",
                "--outdir",
                str(scratch),
                str(DOCX),
            ],
            check=True,
        )
        with pymupdf.open(scratch / DOCX.with_suffix(".pdf").name) as pdf:
            # Some Writer versions omit Word hyperlinks. Rebuild the annotations from the DOCX.
            for page in pdf:
                for existing in page.get_links():
                    page.delete_link(existing)
            for page_number, label, destination, ink in word_links(DOCX):
                page = pdf[page_number]
                for rect in label_rectangles(page, label, ink):
                    if isinstance(destination, int):
                        page.insert_link(
                            {
                                "kind": pymupdf.LINK_GOTO,
                                "from": rect,
                                "page": destination,
                                "to": pymupdf.Point(0, 0),
                            }
                        )
                    else:
                        page.insert_link(
                            {"kind": pymupdf.LINK_URI, "from": rect, "uri": destination}
                        )
            rebuilt = scratch / "linked.pdf"
            pdf.save(rebuilt, garbage=3, deflate=True)
        rebuilt.replace(DOCX.with_suffix(".pdf"))
    if args.preview:
        with pymupdf.open(DOCX.with_suffix(".pdf")) as pdf:
            for index, page in enumerate(pdf, 1):
                page.get_pixmap(dpi=96).save(DIST / f"manual-{index:02d}.png")


if __name__ == "__main__":
    main()
