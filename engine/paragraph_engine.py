import pymupdf

from engine.pdf_engine import standard_font, rgb


def extract_paragraphs(page):
    paragraphs = []

    for block in page.get_text("dict")["blocks"]:

        if block["type"] != 0:
            continue

        lines = []
        spans = []

        for line in block["lines"]:

            if abs(line["dir"][0] - 1) > 0.01:
                continue

            active = [
                s for s in line["spans"]
                if s["text"].strip()
            ]

            if not active:
                continue

            lines.append({
                "text": "".join(s["text"] for s in active),
                "bbox": list(line["bbox"]),
                "origin": list(active[0]["origin"]),
            })

            spans.extend(active)

        if not spans:
            continue

        dominant = max(
            spans,
            key=lambda s: len(s["text"])
        )

        rect = pymupdf.Rect(lines[0]["bbox"])

        for line in lines[1:]:
            rect |= pymupdf.Rect(line["bbox"])

        spacing = [
            lines[i]["origin"][1] -
            lines[i - 1]["origin"][1]
            for i in range(1, len(lines))
        ]

        spacing = [s for s in spacing if s > 0]

        line_height = (
            sum(spacing) / len(spacing)
            if spacing else dominant["size"] * 1.2
        )

        centered = (
            abs((rect.x0 + rect.x1) / 2 -
                page.rect.width / 2) < 12
        )

        paragraphs.append({
            "text": "\n".join(
                line["text"] for line in lines
            ),
            "bbox": list(rect),
            "font": dominant["font"],
            "size": dominant["size"],
            "flags": dominant["flags"],
            "color": dominant["color"],
            "origin": lines[0]["origin"],
            "lines": lines,
            "spans": spans,
            "line_height": line_height,
            "alignment": "Center" if centered else "Left",
        })

    return paragraphs


def wrap_text(text, font, size, width):

    result = []

    for paragraph in text.splitlines():

        words = paragraph.split()

        if not words:
            result.append("")
            continue

        current = ""

        for word in words:

            if font.text_length(word, fontsize=size) > width:
                raise ValueError(
                    "A word exceeds the available paragraph width."
                )

            candidate = (
                f"{current} {word}" if current else word
            )

            if font.text_length(candidate, fontsize=size) <= width:
                current = candidate
            else:
                result.append(current)
                current = word

        if current:
            result.append(current)

    return result


def available_region(page, paragraph):

    rect = pymupdf.Rect(paragraph["bbox"])

    left = rect.x0
    right = rect.x1
    bottom = page.rect.height - 24

    obstacles = []

    for block in page.get_text("dict")["blocks"]:
        box = pymupdf.Rect(block["bbox"])

        if block["type"] == 0:
            intersection = box & rect

            if (
                not intersection.is_empty
                and intersection.get_area() >
                box.get_area() * 0.8
            ):
                continue

        obstacles.append(box)

    for drawing in page.get_drawings():
        box = pymupdf.Rect(drawing["rect"])

        if box.width > 2 and box.height > 2:
            obstacles.append(box)

        for item in drawing["items"]:
            if item[0] == "l":
                p1, p2 = item[1], item[2]

                if abs(p1.y - p2.y) < 0.5:
                    if (
                        max(p1.x, p2.x) > left
                        and min(p1.x, p2.x) < right
                        and p1.y >= rect.y1 - 0.5
                    ):
                        bottom = min(bottom, p1.y - 2)

    for box in obstacles:

        horizontal_overlap = (
            min(right, box.x1) - max(left, box.x0)
        )

        if horizontal_overlap <= 0:
            continue

        if box.y0 >= rect.y1 - 0.5:
            bottom = min(bottom, box.y0 - 2)

    return pymupdf.Rect(
        left,
        rect.y0,
        right,
        max(rect.y1, bottom),
    )


def replace_paragraph(
    doc, page_number, paragraph,
    text, size, alignment, auto_fit=True
):

    page = doc[page_number]

    if page.rotation:
        raise ValueError(
            "Rotated pages are not supported."
        )

    font_name = standard_font(
        paragraph["font"],
        paragraph["flags"]
    )

    font = pymupdf.Font(fontname=font_name)

    if any(
        not font.has_glyph(ord(c))
        for c in text
        if not c.isspace()
    ):
        raise ValueError(
            "Unsupported characters in replacement text."
        )

    region = available_region(page, paragraph)

    size = min(float(size), paragraph["size"])

    if size <= 0:
        raise ValueError("Invalid font size.")

    original_size = size

    spacing_ratio = max(
        1.0,
        paragraph["line_height"] / paragraph["size"]
    )

    baseline = paragraph["origin"][1]

    minimum = min(6.0, size)

    while True:

        lines = wrap_text(
            text, font, size, region.width
        )

        line_height = size * spacing_ratio

        last_baseline = baseline + (
            max(0, len(lines) - 1) * line_height
        )

        required_bottom = (
            last_baseline +
            max(0, -font.descender) * size
        )

        if not lines or required_bottom <= region.y1:
            break

        if not auto_fit or size <= minimum:
            raise ValueError(
                "Paragraph exceeds available space. "
                "Reduce text or font size."
            )

        size = max(minimum, size - 0.25)

    # Remove original text while retaining graphics and images.
    for span in paragraph["spans"]:

        box = pymupdf.Rect(span["bbox"])

        target = pymupdf.Rect(
            box.x0 + 0.02,
            box.y0 + box.height * 0.35,
            box.x1 - 0.02,
            box.y1 - box.height * 0.25,
        )

        if not target.is_empty:
            page.add_redact_annot(
                target,
                fill=False
            )

    page.apply_redactions(
        images=0,
        graphics=0,
        text=0,
    )

    for index, line in enumerate(lines):

        if not line:
            continue

        width = font.text_length(
            line, fontsize=size
        )

        y = baseline + index * line_height

        if alignment == "Center":
            x = region.x0 + (
                region.width - width
            ) / 2

        elif alignment == "Right":
            x = region.x1 - width

        else:
            x = region.x0

        if (
            alignment == "Justify"
            and index < len(lines) - 1
            and len(line.split()) > 1
        ):

            words = line.split()

            total = sum(
                font.text_length(w, fontsize=size)
                for w in words
            )

            gap = (
                region.width - total
            ) / (len(words) - 1)

            for word in words:

                page.insert_text(
                    (x, y),
                    word,
                    fontname=font_name,
                    fontsize=size,
                    color=rgb(paragraph["color"]),
                )

                x += (
                    font.text_length(
                        word, fontsize=size
                    ) + gap
                )

        else:

            page.insert_text(
                (x, y),
                line,
                fontname=font_name,
                fontsize=size,
                color=rgb(paragraph["color"]),
            )

    return {
        "lines": len(lines),
        "font_size": round(size, 2),
        "auto_fitted": size < original_size,
    }
