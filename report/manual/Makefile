PYTHON ?= .venv/bin/python
OFFICE ?= soffice

.PHONY: build pptx check preview word docx check-word preview-word all check-all

build: pptx
	"$(PYTHON)" scripts/export_pdf.py --office "$(OFFICE)"

pptx:
	"$(PYTHON)" src/build_slides.py

check: build
	"$(PYTHON)" scripts/check.py

preview: pptx
	"$(PYTHON)" scripts/export_pdf.py --office "$(OFFICE)" --preview

word: docx
	"$(PYTHON)" word/scripts/export_pdf.py --office "$(OFFICE)"

docx:
	"$(PYTHON)" word/src/build_manual.py

check-word: word
	"$(PYTHON)" word/scripts/check.py

preview-word: docx
	"$(PYTHON)" word/scripts/export_pdf.py --office "$(OFFICE)" --preview

all: build word

check-all: check check-word
