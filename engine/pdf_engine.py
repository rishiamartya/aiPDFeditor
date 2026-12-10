import pymupdf


def extract_text(page):
    elements = []

    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue

        for line in block["lines"]:
            for span in line["spans"]:
                if not span["text"].strip():
                    continue

                elements.append({
                    "text": span["text"],
                    "bbox": list(span["bbox"]),
                    "origin": list(span["origin"]),
                    "font": span["font"],
                    "size": span["size"],
                    "color": span["color"],
                    "flags": span["flags"],
                    "direction": list(line["dir"]),
                })

    return elements


def standard_font(font, flags):
    name = font.lower()
    bold = bool(flags & 16) or "bold" in name
    italic = bool(flags & 2) or "italic" in name

    if "times" in name or flags & 4:
        return {
            (False, False): "tiro",
            (True, False): "tibo",
            (False, True): "tiit",
            (True, True): "tibi",
        }[(bold, italic)]

    if "courier" in name or flags & 8:
        return {
            (False, False): "cour",
            (True, False): "cobo",
            (False, True): "coit",
            (True, True): "cobi",
        }[(bold, italic)]

    return {
        (False, False): "helv",
        (True, False): "hebo",
        (False, True): "heit",
        (True, True): "hebi",
    }[(bold, italic)]


def rgb(color):
    return (
        ((color >> 16) & 255) / 255,
        ((color >> 8) & 255) / 255,
        (color & 255) / 255,
    )



def replace_text(doc, page_number, element, text, size, color):
    page = doc[page_number]

    if page.rotation != 0:
        raise ValueError("Rotated pages are not yet supported.")

    if abs(element["direction"][0] - 1) > 0.01:
        raise ValueError("Rotated text is not yet supported.")

    text = " ".join(text.splitlines())

    rect = pymupdf.Rect(element["bbox"])
    font = standard_font(element["font"], element["flags"])
    font_object = pymupdf.Font(fontname=font)

    if any(not font_object.has_glyph(ord(c)) for c in text):
        raise ValueError("Replacement contains unsupported characters.")

    page_width = page.rect.width
    original_center = (rect.x0 + rect.x1) / 2

    centered = abs(original_center - page_width / 2) < 12

    left_limit = min(24, rect.x0)
    right_limit = max(page_width - 24, rect.x1)

    for other in extract_text(page):
        box = pymupdf.Rect(other["bbox"])

        if all(abs(a-b) < 0.1 for a,b in zip(box,rect)):
            continue

        overlap = min(rect.y1, box.y1) - max(rect.y0, box.y0)

        if overlap <= min(rect.height, box.height) * 0.4:
            continue

        if box.x1 <= rect.x0 + 0.5:
            left_limit = max(left_limit, box.x1 + 2)

        if box.x0 >= rect.x1 - 0.5:
            right_limit = min(right_limit, box.x0 - 2)

    # Respect vertical table borders and nearby graphical boundaries.
    for drawing in page.get_drawings():
        for item in drawing["items"]:
            if item[0] != "l":
                continue

            p1, p2 = item[1], item[2]

            if abs(p1.x - p2.x) > 0.5:
                continue

            if min(p1.y,p2.y) > rect.y0:
                continue

            if max(p1.y,p2.y) < rect.y1:
                continue

            if p1.x <= rect.x0:
                left_limit = max(left_limit, p1.x + 2)

            if p1.x >= rect.x1:
                right_limit = min(right_limit, p1.x - 2)

    if centered:
        available = 2 * min(
            original_center - left_limit,
            right_limit - original_center,
        )
    else:
        available = right_limit - rect.x0

    available = max(1, available)

    # Prevent excessive vertical growth.
    size = min(float(size), element["size"])

    width = font_object.text_length(text, fontsize=size)

    if width > available:
        size *= available / width

    if size < min(6, element["size"]):
        raise ValueError(
            "Text is too long for the available space. "
            "Paragraph reflow is required."
        )

    width = font_object.text_length(text, fontsize=size)

    x = original_center - width / 2 if centered else rect.x0
    y = element["origin"][1]

    target = pymupdf.Rect(
        rect.x0 + 0.05,
        rect.y0 + rect.height * 0.35,
        rect.x1 - 0.05,
        rect.y1 - rect.height * 0.25,
    )

    page.add_redact_annot(target, fill=False)

    page.apply_redactions(
        images=0,
        graphics=0,
        text=0,
    )

    if text:
        page.insert_text(
            pymupdf.Point(x, y),
            text,
            fontname=font,
            fontsize=size,
            color=rgb(color),
            overlay=True,
        )


def render_page(page, scale=2):
    return page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale),
        alpha=False,
    ).tobytes("png")
