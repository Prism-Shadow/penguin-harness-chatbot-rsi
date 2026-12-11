# Chatbot-RSI presentation

The editable source for the 29-slide Chinese lab presentation lives here. The published [PowerPoint](../../docs/Chatbot-RSI.pptx) and [PDF](../../docs/Chatbot-RSI.pdf) are built from the same deck. The companion [Word manual has its own source and build instructions](word/README.md).

## Build and check

From the repository root, enter this directory. On Debian or Ubuntu, install the system packages for PDF export and Chinese and monospace typography.

```sh
cd report/manual
sudo apt-get install make python3-venv libreoffice-impress python3-uno fonts-noto-cjk fonts-jetbrains-mono
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make check
```

Use Python 3.11 for the pinned dependencies. `make check` writes `dist/Chatbot-RSI.pptx` and `dist/Chatbot-RSI.pdf` and checks slide text, speaker notes, PDF bookmarks, link targets and text placement. The build reads local assets and experiment results. It can run offline once the dependencies are installed.

| Command | Output |
| --- | --- |
| `make pptx` | Editable PowerPoint slides and a link manifest in `dist/` |
| `make build` | PowerPoint and PDF |
| `make preview` | A PNG for each PDF page in `dist/` |

Override `PYTHON` or `OFFICE` on the make command line if the tools are installed elsewhere. To update the published files after checking a revision, run `cp dist/Chatbot-RSI.pptx dist/Chatbot-RSI.pdf ../../docs/`.

## Edit the slides

- [src/build_slides.py](src/build_slides.py) contains the Chinese text, speaker notes, source links and slide composition in page order. The five sections cover the experiment, preparation, desktop workflow, command-line workflow and results.
- [examples/](examples/) contains the shared account setup and launcher snippets used by the deck and the companion Word manual.
- [src/layout.py](src/layout.py) defines typography, colors, cards, tables and charts in PowerPoint points on a 960 × 540 canvas. Text and charts drawn from shapes remain editable in PowerPoint.
- [assets/](assets/) holds the desktop captures and the exact screenshot crops used in the deck. Slide 12 shows selected fields from an environment check and fake-question preflight. Slide 16 reads [the archived trajectory](../trajectory_full.json). Slide 19 uses the [Chinese fitting-regime figure](../figures/fig4_fitting_regime_zh.pdf).
- [scripts/export_pdf.py](scripts/export_pdf.py) exports through LibreOffice and restores chapter bookmarks and clickable areas. [scripts/check.py](scripts/check.py) verifies the resulting files.

The selected preflight fields are preserved in [assets/preflight.html](assets/preflight.html). To recapture the shared PNG after editing the excerpt, use headless Chromium with DejaVu Sans Mono installed:

```sh
chromium --headless --hide-scrollbars --force-device-scale-factor=1 --window-size=655,333 \
  --screenshot="$PWD/assets/preflight.png" "file://$PWD/assets/preflight.html"
```

## Build both lessons

From this directory, install the Word dependencies as well (`libreoffice-writer`, `fonts-dejavu-core`, and `.venv/bin/python -m pip install -r word/requirements.txt`). Run `make check-all` to build and validate the PPTX, DOCX and both PDFs. Their public copies live in [docs/](../../docs/).

The PrismShadow wordmark, cover wave and LibreOffice UNO helper come from the [Router Lab manual](https://github.com/Prism-Shadow/penguin-harness-llm-dev/tree/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/manual).
