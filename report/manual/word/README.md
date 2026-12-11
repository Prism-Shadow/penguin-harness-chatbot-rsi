# Chatbot-RSI Word lab manual

This directory contains the source for the editable [Word lab manual](../../../docs/Chatbot-RSI-Lab-Manual.docx) and its [PDF](../../../docs/Chatbot-RSI-Lab-Manual.pdf). The published manual has 29 pages. Its six chapters use native Word headings and numbering.

## Build from the repository root

```sh
cd report/manual
sudo apt-get install make bash python3-venv libreoffice-writer fonts-noto-cjk fonts-dejavu-core
python3 -m venv .venv
.venv/bin/python -m pip install -r word/requirements.txt
make check-word
```

Use Python 3.11 with the pinned dependencies. The build reads the inputs in this checkout and writes `dist/Chatbot-RSI-Lab-Manual.docx` and `dist/Chatbot-RSI-Lab-Manual.pdf`. Use `make docx` for Word alone, or `make preview-word` to generate a PNG for every PDF page. To build both lessons, install the [presentation system dependencies](../README.md#build-and-check) as well and run `make check-all`.

## Export with Microsoft Word

The published handout PDF was exported with Microsoft Word for Microsoft 365. On Windows with desktop Word installed, run the following in PowerShell from `report/manual/` to export the published DOCX through Word. The script writes `dist/Chatbot-RSI-Lab-Manual.pdf` with heading bookmarks. Omit `-InputFile` to export the result of `make docx` instead.

```powershell
.\word\scripts\export_word_pdf.ps1 -InputFile ..\..\docs\Chatbot-RSI-Lab-Manual.docx
```

The portable `make word` target uses LibreOffice Writer. Font metrics and line breaks can differ between the two PDF engines.

## Edit the manual

| Location | Contents |
| --- | --- |
| [src/build_manual.py](src/build_manual.py) | Page-by-page Chinese text, commands, tables, illustration placements and captions |
| [src/layout.py](src/layout.py) | Page size, headers and footers, paragraph styles, heading numbering, image sizing and Word page jumps |
| [assets/](assets/) | Three screenshot crops specific to the Word layout |
| [../assets/](../assets/) | Shared workbench, download, model-selection and preflight captures |
| [../examples/](../examples/) | The Bash account setup and launcher function also used in the presentation |
| [../../figures/](../../figures/) | The Chinese trajectory and fitting-regime figures, rasterized from their PDFs during the Word build |
| [scripts/export_pdf.py](scripts/export_pdf.py) and [scripts/word_links.py](scripts/word_links.py) | Writer PDF export and restoration of link rectangles, URI targets and internal page destinations from the DOCX |
| [scripts/check.py](scripts/check.py) | Checks the editable document, image count, headings, PDF bookmarks, page links, text placement and Bash syntax |

After reviewing a rebuild, copy the two `dist/Chatbot-RSI-Lab-Manual.*` files to `../../docs/` to update the published copies.
