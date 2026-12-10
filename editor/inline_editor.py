from nicegui import ui


def create_inline_editor(element, zoom, on_save, on_cancel):

    x0, y0, x1, y1 = element["bbox"]

    font_name = element["font"].lower()
    flags = element["flags"]

    if "times" in font_name or flags & 4:
        family = "Times New Roman, serif"
    elif "courier" in font_name or flags & 8:
        family = "Courier New, monospace"
    else:
        family = "Arial, sans-serif"

    weight = "bold" if flags & 16 else "normal"
    italic = "italic" if flags & 2 else "normal"

    width = max((x1 - x0) * zoom + 12, 80)
    height = max((y1 - y0) * zoom + 8, 24)

    with ui.element("div").style(
        "position: absolute;"
        f"left: {x0 * zoom}px;"
        f"top: {y0 * zoom}px;"
        f"width: {width}px;"
        "z-index: 100;"
        "background: white;"
        "outline: 2px solid #2563eb;"
        "box-shadow: 0 2px 12px #0003;"
    ) as container:

        field = ui.textarea(
            value=element["text"]
        ).props(
            "autofocus autogrow borderless dense"
        ).style(
            "width: 100%;"
            f"min-height: {height}px;"
            f"font-family: {family};"
            f"font-size: {element['size'] * zoom}px;"
            f"font-weight: {weight};"
            f"font-style: {italic};"
            f"color: #{element['color']:06x};"
            "padding: 0 2px;"
        )

        def save():
            on_save(field.value or "")

        with ui.row().classes(
            "items-center gap-1 bg-white"
        ).style(
            "position: absolute;"
            "top: 100%;"
            "right: 0;"
            "padding: 3px;"
            "border: 1px solid #cbd5e1;"
            "white-space: nowrap;"
        ):

            ui.button(
                icon="check",
                on_click=save
            ).props(
                "dense flat color=positive"
            ).tooltip("Apply changes")

            ui.button(
                icon="close",
                on_click=on_cancel
            ).props(
                "dense flat color=negative"
            ).tooltip("Cancel")

        field.on(
            "keydown.ctrl.enter",
            lambda: save()
        )

        field.on(
            "keydown.meta.enter",
            lambda: save()
        )

        field.on(
            "keydown.esc",
            lambda: on_cancel()
        )

    return container
