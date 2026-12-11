PYTHON ?= .venv/bin/python
OFFICE ?= soffice

.PHONY: build pptx check preview

build: pptx
	$(PYTHON) scripts/export_pdf.py --office "$(OFFICE)"

pptx:
	$(PYTHON) src/build_slides.py

check: build
	$(PYTHON) scripts/check.py

preview: pptx
	$(PYTHON) scripts/export_pdf.py --office "$(OFFICE)" --preview
