import io
import json
import uuid
from pathlib import Path

import pymupdf
from docx import Document
from docx.shared import Pt, Inches, RGBColor

from engine.pdf_engine import standard_font, rgb


def detect_tables(page):
    results = []

    for index, table in enumerate(page.find_tables().tables):
        rows = table.extract()
        cells = []

        for r, row in enumerate(table.rows):
            for c, box in enumerate(row.cells):
                if box is None:
                    continue

                rect = pymupdf.Rect(box)

                text = page.get_textbox(rect).strip()

                cells.append({
                    "row": r,
                    "col": c,
                    "bbox": list(rect),
                    "text": text,
                })

        results.append({
            "index": index,
            "bbox": list(table.bbox),
            "rows": table.row_count,
            "cols": table.col_count,
            "data": rows,
            "cells": cells,
        })

    return results


def replace_cell(page, cell, text, size=10):
    rect = pymupdf.Rect(cell["bbox"])
    inner = pymupdf.Rect(
        rect.x0 + 2,
        rect.y0 + 1,
        rect.x1 - 2,
        rect.y1 - 1,
    )

    if inner.is_empty:
        raise ValueError("Cell is too small.")

    spans = []

    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue

        for line in block["lines"]:
            for span in line["spans"]:
                box = pymupdf.Rect(span["bbox"])

                if rect.contains(box):
                    spans.append(span)

    font = "helv"
    color = (0, 0, 0)

    if spans:
        dominant = max(
            spans,
            key=lambda s: len(s["text"])
        )

        font = standard_font(
            dominant["font"],
            dominant["flags"]
        )

        size = min(size, dominant["size"])
        color = rgb(dominant["color"])

    # Test text fitting before changing the document.
    while size >= 5:
        shape = page.new_shape()

        remaining = shape.insert_textbox(
            inner,
            text,
            fontsize=size,
            fontname=font,
            color=color,
        )

        if remaining >= 0:
            break

        size -= 0.25

    else:
        raise ValueError(
            "Text cannot fit inside the selected cell."
        )

    for span in spans:
        box = pymupdf.Rect(span["bbox"])

        page.add_redact_annot(
            pymupdf.Rect(
                box.x0 + 0.02,
                box.y0 + box.height * 0.35,
                box.x1 - 0.02,
                box.y1 - box.height * 0.25,
            ),
            fill=False,
        )

    if spans:
        page.apply_redactions(
            images=0,
            graphics=0,
            text=0,
        )

    result = page.insert_textbox(
        inner,
        text,
        fontsize=size,
        fontname=font,
        color=color,
    )

    if result < 0:
        raise ValueError("Cell insertion failed.")

    return round(size, 2)


def detect_images(page):
    return [
        {
            "xref": item["xref"],
            "bbox": list(item["bbox"]),
            "width": item["width"],
            "height": item["height"],
        }
        for item in page.get_image_info(xrefs=True)
        if item["xref"] > 0
    ]


def image_occurrences(doc, xref):
    return sum(
        item["xref"] == xref
        for page in doc
        for item in page.get_image_info(xrefs=True)
    )


def replace_image(page, image, data):
    page.replace_image(
        image["xref"],
        stream=data,
    )


def remove_image(page, image):
    page.delete_image(image["xref"])


def ocr_page(page, language="eng"):
    textpage = page.get_textpage_ocr(
        language=language,
        dpi=300,
        full=True,
    )

    return page.get_text(
        "dict",
        textpage=textpage,
    )


def searchable_pdf(page, language="eng"):
    pix = page.get_pixmap(
        dpi=300,
        alpha=False,
    )

    return pix.pdfocr_tobytes(
        language=language,
    )


def add_formatted_span(paragraph, span):
    run = paragraph.add_run(span["text"])

    run.font.name = span["font"].split("+")[-1]
    run.font.size = Pt(span["size"])

    flags = span["flags"]

    run.bold = bool(flags & 16)
    run.italic = bool(flags & 2)

    color = span["color"]

    run.font.color.rgb = RGBColor(
        (color >> 16) & 255,
        (color >> 8) & 255,
        color & 255,
    )


def add_word_table(document, page, table):
    word_table = document.add_table(
        rows=table["rows"],
        cols=table["cols"],
    )

    word_table.style = "Table Grid"

    for r, row in enumerate(table["data"]):
        for c, value in enumerate(row):
            if value is not None:
                word_table.cell(r, c).text = str(value)

    # Infer merged cells from detected cell geometry.
    xs = sorted({
        round(x, 2)
        for cell in table["cells"]
        for x in (
            cell["bbox"][0],
            cell["bbox"][2],
        )
    })

    ys = sorted({
        round(y, 2)
        for cell in table["cells"]
        for y in (
            cell["bbox"][1],
            cell["bbox"][3],
        )
    })

    if (
        len(xs) == table["cols"] + 1
        and len(ys) == table["rows"] + 1
    ):
        for cell in table["cells"]:
            x0, y0, x1, y1 = cell["bbox"]

            c0 = min(
                range(len(xs)),
                key=lambda i: abs(xs[i] - x0)
            )

            c1 = min(
                range(len(xs)),
                key=lambda i: abs(xs[i] - x1)
            ) - 1

            r0 = min(
                range(len(ys)),
                key=lambda i: abs(ys[i] - y0)
            )

            r1 = min(
                range(len(ys)),
                key=lambda i: abs(ys[i] - y1)
            ) - 1

            if r1 > r0 or c1 > c0:
                try:
                    merged = word_table.cell(
                        r0, c0
                    ).merge(
                        word_table.cell(r1, c1)
                    )

                    merged.text = cell["text"]

                except (ValueError, IndexError):
                    pass

    return word_table


def export_word_basic(doc):
    document = Document()

    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10)

    for page_index, page in enumerate(doc):

        if page_index:
            document.add_page_break()

        tables = detect_tables(page)
        table_rects = [
            pymupdf.Rect(t["bbox"])
            for t in tables
        ]

        items = []

        for table in tables:
            items.append({
                "type": "table",
                "bbox": table["bbox"],
                "data": table,
            })

        for block in page.get_text("dict")["blocks"]:
            box = pymupdf.Rect(block["bbox"])

            inside_table = any(
                not (box & tr).is_empty
                and (box & tr).get_area()
                >= box.get_area() * 0.8
                for tr in table_rects
            )

            if inside_table and block["type"] == 0:
                continue

            items.append({
                "type": "text" if block["type"] == 0 else "image",
                "bbox": block["bbox"],
                "data": block,
            })

        items.sort(
            key=lambda item: (
                round(item["bbox"][1], 1),
                item["bbox"][0],
            )
        )

        for item in items:
            data = item["data"]

            if item["type"] == "table":
                add_word_table(document, page, data)

            elif item["type"] == "text":
                paragraph = document.add_paragraph()

                paragraph.paragraph_format.space_after = Pt(3)

                for index, line in enumerate(data["lines"]):

                    if index:
                        paragraph.add_run(" ")

                    for span in line["spans"]:
                        add_formatted_span(
                            paragraph, span
                        )

            elif item["type"] == "image":
                try:
                    document.add_picture(
                        io.BytesIO(data["image"]),
                        width=Inches(
                            min(
                                6.5,
                                (item["bbox"][2]
                                 - item["bbox"][0]) / 72
                            )
                        ),
                    )

                except Exception:
                    document.add_paragraph(
                        "[Image could not be reconstructed]"
                    )

    buffer = io.BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def save_project(doc, filename):
    folder = Path("storage")
    folder.mkdir(exist_ok=True)

    project_id = uuid.uuid4().hex[:12]

    path = folder / f"{project_id}.pdf"

    path.write_bytes(
        doc.tobytes(
            garbage=4,
            deflate=True,
        )
    )

    metadata = {
        "id": project_id,
        "filename": Path(filename).name,
        "path": str(path),
    }

    (folder / f"{project_id}.json").write_text(
        json.dumps(metadata, indent=2)
    )

    return project_id


def list_projects():
    projects = []

    for path in Path("storage").glob("*.json"):
        try:
            item = json.loads(path.read_text())

            if Path(item["path"]).exists():
                projects.append(item)

        except Exception:
            continue

    return projects


def export_word(doc):
    import tempfile
    import logging
    from pathlib import Path

    try:
        from pdf2docx import Converter

        with tempfile.TemporaryDirectory() as folder:

            source = Path(folder) / "source.pdf"
            output = Path(folder) / "editable.docx"

            source.write_bytes(doc.tobytes())

            converter = Converter(str(source))

            try:
                converter.convert(
                    str(output),
                    start=0,
                    end=None,
                    multi_processing=False,
                )
            finally:
                converter.close()

            if not output.exists():
                raise RuntimeError("DOCX conversion failed.")

            data = output.read_bytes()

            if not data:
                raise RuntimeError("Empty Word document.")

            return data

    except Exception:
        logging.exception(
            "Layout conversion failed. Using basic Word export."
        )
        return export_word_basic(doc)
