<p align="center">
  <img src="assets/logo.svg" width="140" alt="aiPDFeditor">
</p>

<h1 align="center">aiPDFeditor</h1>

<p align="center">
An intelligent, lightweight, local-first PDF editor for macOS.
</p>

<p align="center">
  <img src="https://img.shields.io/github/v/release/rishiamartya/aiPDFeditor?color=115E59">
  <img src="https://img.shields.io/badge/License-MIT-115E59">
  <img src="https://img.shields.io/badge/Platform-macOS-black?logo=apple">
  <img src="https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white">
  <img src="https://img.shields.io/badge/Swift-F05138?logo=swift&logoColor=white">
  <img src="https://img.shields.io/badge/Processing-Local-115E59">
</p>

---

## Overview

aiPDFeditor is a lightweight PDF editing application developed
by Amartya Rishi. It combines a native macOS Swift interface
with a Python document processing engine.

It enables practical PDF editing and document reconstruction
without requiring paid AI APIs or cloud document processing.

## Download

[macOS Releases](https://github.com/rishiamartya/aiPDFeditor/releases)

Binary availability is subject to dependency licensing review.

## Features

- Direct inline PDF text editing
- Paragraph editing and automatic text fitting
- Automatic table detection and cell editing
- Merged-cell inference
- Image replacement and removal
- Optical character recognition (OCR)
- Searchable scanned PDF generation
- Editable Microsoft Word export
- PDF export
- Undo and redo
- Local project saving and recovery
- Native macOS interface

## Installation

1. Download the available DMG matching your Mac architecture.
2. Open the DMG.
3. Drag aiPDFeditor into Applications.
4. Launch the application.

Current builds are ad-hoc signed and not Apple-notarised.
Cross-device compatibility requires further testing.

## Usage

1. Launch aiPDFeditor.
2. Open a PDF document.
3. Select the required editing mode.
4. Edit text, paragraphs, tables or images.
5. Export the modified PDF or editable Word document.

Always verify exported documents before official use.

## Architecture

    aiPDFeditor.app
           |
    Native Swift interface
           |
    WebKit / WKWebView
           |
    NiceGUI interface
           |
    Python document processing engine
           |
    PyMuPDF / pdf2docx / Tesseract

## Technology Stack

| Component | Technology |
|-----------|------------|
| Native interface | Swift |
| Embedded interface | WebKit |
| Application framework | NiceGUI |
| Backend | Python |
| PDF processing | PyMuPDF |
| Word reconstruction | pdf2docx |
| DOCX generation | python-docx |
| OCR | Tesseract |
| Packaging | PyInstaller |
| Distribution | GitHub |

## Run from Source

    git clone https://github.com/rishiamartya/aiPDFeditor.git
    cd aiPDFeditor
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:8080 in your browser.

OCR additionally requires compatible Tesseract language data.
Python and dependency compatibility may vary.

## Privacy

Document processing is designed to take place locally.
No paid external AI service is required.

Do not expose the local application server to the public internet.

## Citation and Attribution

**If you use aiPDFeditor in research, academic publications,
software development, institutional projects or other work,
please cite and acknowledge its original developer,
Amartya Rishi.**

### Suggested Citation

Rishi, A. (2026). *aiPDFeditor* (Version 1.0.0)
[Computer software].
https://github.com/rishiamartya/aiPDFeditor

### BibTeX

    @software{rishi2026aipdfeditor,
      author  = {Rishi, Amartya},
      title   = {aiPDFeditor},
      year    = {2026},
      version = {1.0.0},
      url     = {https://github.com/rishiamartya/aiPDFeditor}
    }

Citation metadata is available in [CITATION.cff](CITATION.cff).

Academic citation is requested. Legal reuse conditions are
governed by the applicable software licenses.

## Limitations

Complex PDF layouts, embedded fonts, scanned documents
and tables may not reconstruct perfectly.

Always retain original documents and verify edited outputs.

## Contributing

Contributions and bug reports are welcome.

- [Contribution Guidelines](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Security Policy](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Disclaimer](DISCLAIMER.md)

## License

Original aiPDFeditor source code is licensed under the
[MIT License](LICENSE).

Third-party dependencies retain their respective licenses.
See [Third-Party Notices](THIRD_PARTY_NOTICES.md).

## Developer

**Amartya Rishi**

Creator and original developer.

GitHub: [@rishiamartya](https://github.com/rishiamartya)

---

<p align="center">
Designed and developed by Amartya Rishi.
</p>
