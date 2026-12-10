import base64
import inspect
from pathlib import Path

import pymupdf
from nicegui import ui
from editor.document_tools import install_document_tools
from engine.paragraph_engine import (
    extract_paragraphs,
    replace_paragraph,
)
from editor.inline_editor import create_inline_editor

from engine.pdf_engine import (
    extract_text,
    replace_text,
    render_page,
)


@ui.page("/")
def main():

    ui.colors(
        primary="#2563eb",
        secondary="#475569",
        accent="#0ea5e9",
    )

    ui.add_head_html("""
    <style>
    body {
        background: #e2e8f0;
        font-family: Arial, sans-serif;
    }
    .nicegui-content {
        padding: 0 !important;
        gap: 0 !important;
    }
    .q-btn {
        text-transform: none;
    }
    .pdf-text-region {
        cursor: text;
        border: 1px solid transparent;
        background: transparent;
        box-sizing: border-box;
    }
    .pdf-text-region:hover {
        border: 1px solid #2563eb;
        background: rgba(37,99,235,0.12);
    }
    </style>
    """)

    state = {
        "doc": None,
        "page": 0,
        "zoom": 1.0,
        "filename": "",
        "editing": False,
        "inline": None,
        "edit_mode": "Inline",
        "selected": None,
        "undo": [],
        "redo": [],
    }

    def snapshot():
        return state["doc"].tobytes()

    def restore(data):
        new_doc = pymupdf.open(stream=data, filetype="pdf")
        state["doc"].close()
        state["doc"] = new_doc
        state["selected"] = None
        render()

    def undo():
        if not state["undo"]:
            return
        state["redo"].append(snapshot())
        restore(state["undo"].pop())
        ui.notify("Change undone")

    def redo():
        if not state["redo"]:
            return
        state["undo"].append(snapshot())
        restore(state["redo"].pop())
        ui.notify("Change restored")

    def select_text(element):
        state["selected"] = element

        text_input.set_value(element["text"])
        font_input.set_value(element["font"])
        size_input.set_value(round(element["size"], 2))
        color_input.set_value(f'#{element["color"]:06x}')

        edit_dialog.open()

    def apply_edit():
        element = state["selected"]

        if element is None:
            return

        previous = snapshot()

        try:
            size = float(size_input.value)
            color = int(color_input.value.lstrip("#"), 16)

            if not 1 <= size <= 200:
                raise ValueError("Invalid font size.")

            if not 0 <= color <= 0xFFFFFF:
                raise ValueError("Invalid colour.")

            replace_text(
                state["doc"],
                state["page"],
                element,
                text_input.value or "",
                size,
                color,
            )

            state["undo"].append(previous)
            state["undo"] = state["undo"][-30:]
            state["redo"].clear()
            state["selected"] = None

            edit_dialog.close()
            render()
            ui.notify("PDF text updated", type="positive")

        except Exception as error:
            restore(previous)
            state["selected"] = element
            ui.notify(str(error), type="negative")


    def start_inline(element, parent):

        if state["inline"] is not None:
            state["inline"].delete()
            state["inline"] = None

        def cancel():
            state["inline"] = None
            render()

        def save(text):
            previous = snapshot()

            try:
                replace_text(
                    state["doc"],
                    state["page"],
                    element,
                    text,
                    element["size"],
                    element["color"],
                )

                state["undo"].append(previous)
                state["undo"] = state["undo"][-30:]
                state["redo"].clear()
                state["inline"] = None

                render()

                ui.notify(
                    "Text updated",
                    type="positive"
                )

            except Exception as error:
                state["inline"] = None
                restore(previous)
                ui.notify(str(error), type="negative")

        with parent:
            state["inline"] = create_inline_editor(
                element,
                state["zoom"],
                save,
                cancel,
            )

    def handle_text_click(element, parent):
        if state["edit_mode"] == "Paragraph":
            open_paragraph(element)
        elif state["edit_mode"] == "Inline":
            start_inline(element, parent)
        else:
            select_text(element)

    def change_edit_mode(e):
        state["edit_mode"] = e.value
        render()


    def open_paragraph(element):

        state["selected_paragraph"] = element

        paragraph_input.set_value(
            element["text"].replace("\\n", " ")
        )

        paragraph_size.set_value(
            round(element["size"], 2)
        )

        paragraph_alignment.set_value(
            element["alignment"]
        )

        paragraph_dialog.open()

    def apply_paragraph():

        element = state.get("selected_paragraph")

        if element is None:
            return

        previous = snapshot()

        try:

            result = replace_paragraph(
                state["doc"],
                state["page"],
                element,
                paragraph_input.value or "",
                float(paragraph_size.value),
                paragraph_alignment.value,
                paragraph_auto_fit.value,
            )

            state["undo"].append(previous)
            state["undo"] = state["undo"][-30:]
            state["redo"].clear()

            paragraph_dialog.close()

            state["selected_paragraph"] = None

            render()

            ui.notify(
                f'Paragraph updated: {result["lines"]} lines, '
                f'{result["font_size"]} pt',
                type="positive"
            )

        except Exception as error:

            restore(previous)

            ui.notify(
                str(error),
                type="negative"
            )

    def render():
        state["inline"] = None
        workspace.clear()

        doc = state["doc"]

        if doc is None:
            with workspace:
                with ui.column().classes(
                    "items-center gap-4 p-12"
                ):
                    ui.icon(
                        "picture_as_pdf", size="90px"
                    ).classes("text-blue-600")

                    ui.label(
                        "Welcome to aiPDFeditor"
                    ).classes("text-3xl font-bold")

                    ui.label(
                        "Open a PDF to begin editing"
                    ).classes("text-slate-500")

                    ui.button(
                        "Choose PDF",
                        icon="upload_file",
                        on_click=upload_dialog.open,
                    )
            return

        page = doc[state["page"]]
        zoom = state["zoom"]

        width = page.rect.width * zoom
        height = page.rect.height * zoom

        encoded = base64.b64encode(
            render_page(page)
        ).decode()

        elements = (
            extract_paragraphs(page)
            if state["edit_mode"] == "Paragraph"
            else extract_text(page)
        )

        with workspace:

            with ui.element("div").style(
                f"position: relative;"
                f"width: {width}px;"
                f"height: {height}px;"
                "flex-shrink: 0;"
                "background: white;"
                "box-shadow: 0 4px 20px #0002;"
            ) as page_canvas:

                ui.image(
                    f"data:image/png;base64,{encoded}"
                ).style(
                    "position: absolute;"
                    "inset: 0;"
                    "width: 100%;"
                    "height: 100%;"
                )

                if state["editing"] and page.rotation == 0:

                    for element in elements:

                        x0, y0, x1, y1 = element["bbox"]

                        region = ui.element("div").classes(
                            "pdf-text-region"
                        ).style(
                            "position: absolute;"
                            f"left: {x0 * zoom}px;"
                            f"top: {y0 * zoom}px;"
                            f"width: {(x1-x0) * zoom}px;"
                            f"height: {(y1-y0) * zoom}px;"
                        )

                        region.on(
                            "click",
                            lambda e, item=element, parent=page_canvas: handle_text_click(item, parent),
                        )

        page_label.set_text(
            f'{state["page"] + 1} / {len(doc)}'
        )

        zoom_label.set_text(
            f"{round(zoom * 100)}%"
        )

        file_label.set_text(state["filename"])

        status_label.set_text(
            f"{len(elements)} editable text regions detected"
            if elements else
            "No native text detected. OCR required."
        )

        edit_button.set_enabled(True)
        export_button.set_enabled(True)
        undo_button.set_enabled(bool(state["undo"]))
        redo_button.set_enabled(bool(state["redo"]))

    async def upload_pdf(e):
        doc = None

        try:
            if hasattr(e, "file"):
                data = e.file.read()

                if inspect.isawaitable(data):
                    data = await data

                filename = e.file.name

            else:
                data = e.content.read()
                filename = e.name

            doc = pymupdf.open(
                stream=data,
                filetype="pdf",
            )

            if doc.needs_pass:
                raise ValueError("Password-protected PDF")

            if not len(doc):
                raise ValueError("Empty PDF")

            if state["doc"] is not None:
                state["doc"].close()

            state.update(
                doc=doc,
                page=0,
                zoom=1.0,
                filename=filename,
                editing=False,
                selected=None,
                undo=[],
                redo=[],
            )

            edit_button.props(remove="outline")
            edit_button.set_text("Edit Text")

            upload_dialog.close()
            render()

            ui.notify(
                "PDF loaded successfully",
                type="positive",
            )

        except Exception as error:
            if doc is not None and doc is not state["doc"]:
                doc.close()

            ui.notify(str(error), type="negative")

    def navigate(direction):
        if state["doc"] is None:
            return

        state["page"] = max(
            0,
            min(
                len(state["doc"]) - 1,
                state["page"] + direction,
            ),
        )

        render()

    def zoom(direction):
        state["zoom"] = max(
            0.25,
            min(3.0, state["zoom"] + direction),
        )
        render()

    def reset_zoom():
        state["zoom"] = 1.0
        render()

    def toggle_edit():
        if state["doc"] is None:
            return

        state["editing"] = not state["editing"]

        if state["editing"]:
            edit_button.set_text("Exit Text Editing")
            edit_button.props("outline")

            ui.notify(
                "Click any existing text to edit it"
            )
        else:
            edit_button.set_text("Edit Text")
            edit_button.props(remove="outline")

        render()

    def export_pdf():
        if state["doc"] is None:
            return

        filename = Path(state["filename"]).stem

        data = state["doc"].tobytes(
            garbage=4,
            deflate=True,
        )

        ui.download(
            data,
            filename=f"{filename}_edited.pdf",
            media_type="application/pdf",
        )

        ui.notify("PDF exported", type="positive")

    with ui.header().classes(
        "items-center bg-slate-900 text-white px-5"
    ):
        ui.icon("picture_as_pdf", size="32px")

        ui.label("aiPDFeditor").classes(
            "text-2xl font-bold"
        )

        ui.label("Intelligent PDF Editor").classes(
            "text-sm text-slate-300"
        )

        ui.space()
        file_label = ui.label("No document loaded")

    with ui.row().classes(
        "w-full items-center bg-white px-4 py-2 "
        "shadow-sm gap-3"
    ):

        ui.button(
            "Open PDF",
            icon="upload_file",
            on_click=lambda: upload_dialog.open(),
        )

        ui.separator().props("vertical")

        undo_button = ui.button(
            icon="undo", on_click=undo
        ).props("flat round")

        redo_button = ui.button(
            icon="redo", on_click=redo
        ).props("flat round")

        ui.separator().props("vertical")

        ui.button(
            icon="chevron_left",
            on_click=lambda: navigate(-1),
        ).props("flat round")

        page_label = ui.label("0 / 0")

        ui.button(
            icon="chevron_right",
            on_click=lambda: navigate(1),
        ).props("flat round")

        ui.separator().props("vertical")

        ui.button(
            icon="remove",
            on_click=lambda: zoom(-0.1),
        ).props("flat round")

        zoom_label = ui.label("100%")

        ui.button(
            icon="add",
            on_click=lambda: zoom(0.1),
        ).props("flat round")

        ui.button(
            "Reset",
            on_click=reset_zoom,
        ).props("flat")

        ui.space()

        export_button = ui.button(
            "Export PDF",
            icon="download",
            on_click=export_pdf,
        )

    with ui.row().classes(
        "w-full flex-nowrap items-stretch gap-0"
    ).style(
        "height: calc(100dvh - 145px);"
        "overflow: hidden;"
    ):

        with ui.column().classes(
            "bg-white p-4 gap-3 border-r shrink-0"
        ).style(
            "width: 210px;"
            "height: 100%;"
            "overflow-y: auto;"
        ):

            ui.label("WORKSPACE").classes(
                "text-xs font-bold text-slate-500"
            )

            ui.button(
                "Open Document",
                icon="folder_open",
                on_click=lambda: upload_dialog.open(),
            ).props("flat").classes("w-full")

            ui.separator()

            ui.label("EDITOR TOOLS").classes(
                "text-xs font-bold text-slate-500"
            )

            edit_button = ui.button(
                "Edit Text",
                icon="edit",
                on_click=toggle_edit,
            ).classes("w-full")

            ui.label("TEXT EDITING MODE").classes(
                "text-xs font-bold text-slate-500"
            )

            ui.radio(
                ["Inline", "Paragraph", "Advanced"],
                value="Inline",
                on_change=change_edit_mode,
            ).props("dense").classes("w-full")

            ui.label(
                "Click text to edit directly. "
                "Cmd + Enter applies changes. "
                "Esc cancels."
            ).classes("text-xs text-slate-500")

            ui.separator()

            install_document_tools(state, render, snapshot, restore)

        with ui.element("div").style(
            "flex: 1;"
            "min-width: 0;"
            "height: 100%;"
            "overflow: auto;"
            "background: #e2e8f0;"
        ):

            workspace = ui.column().style(
                "min-width: 100%;"
                "width: max-content;"
                "min-height: 100%;"
                "align-items: center;"
                "padding: 32px;"
                "box-sizing: border-box;"
            )

    with ui.row().classes(
        "w-full bg-white px-4 py-1 items-center"
    ):
        status_label = ui.label(
            "Ready"
        ).classes("text-xs text-slate-500")

        ui.space()

        ui.label(
            "aiPDFeditor | Native PDF Engine"
        ).classes("text-xs text-slate-500")

    with ui.dialog() as upload_dialog:
        with ui.card().classes("w-96"):

            ui.label("Open PDF Document").classes(
                "text-xl font-bold"
            )

            ui.upload(
                on_upload=upload_pdf,
                auto_upload=True,
                max_files=1,
                max_file_size=100 * 1024 * 1024,
            ).props(
                'accept=".pdf"'
            ).classes("w-full")

            ui.button(
                "Close",
                on_click=upload_dialog.close,
            ).props("flat")

    with ui.dialog() as edit_dialog:
        with ui.card().classes("w-full max-w-lg"):

            ui.label("Edit PDF Text").classes(
                "text-xl font-bold"
            )

            text_input = ui.textarea(
                "Text content"
            ).classes("w-full")

            font_input = ui.input(
                "Detected original font"
            ).props("readonly").classes("w-full")

            with ui.row().classes("w-full"):

                size_input = ui.number(
                    "Font size",
                    value=12,
                    min=1,
                    max=200,
                    step=0.1,
                )

                color_input = ui.input(
                    "Text colour",
                    value="#000000",
                )

            ui.label(
                "Font substitution may occur. "
                "Text automatically expands into available space and adjusts font size."
            ).classes("text-xs text-slate-500")

            with ui.row().classes(
                "w-full justify-end"
            ):
                ui.button(
                    "Cancel",
                    on_click=edit_dialog.close,
                ).props("flat")

                ui.button(
                    "Apply Changes",
                    icon="check",
                    on_click=apply_edit,
                )


    with ui.dialog() as paragraph_dialog:

        with ui.card().style(
            "width: 720px; max-width: 95vw;"
        ):

            ui.label(
                "Edit Paragraph"
            ).classes("text-xl font-bold")

            paragraph_input = ui.textarea(
                "Paragraph content"
            ).props(
                "outlined autogrow"
            ).classes("w-full").style(
                "min-height: 180px;"
            )

            with ui.row().classes("w-full items-center"):

                paragraph_size = ui.number(
                    "Font size",
                    value=12,
                    min=1,
                    max=200,
                    step=0.1,
                )

                paragraph_alignment = ui.select(
                    ["Left", "Center", "Right", "Justify"],
                    value="Left",
                    label="Alignment",
                ).classes("flex-grow")

            paragraph_auto_fit = ui.checkbox(
                "Automatically fit available space",
                value=True,
            )

            ui.label(
                "Text wraps within the original paragraph width. "
                "Expansion uses available space below the paragraph."
            ).classes("text-xs text-slate-500")

            with ui.row().classes("w-full justify-end"):

                ui.button(
                    "Cancel",
                    on_click=paragraph_dialog.close,
                ).props("flat")

                ui.button(
                    "Apply Paragraph",
                    icon="check",
                    on_click=apply_paragraph,
                )


    edit_button.disable()
    export_button.disable()
    undo_button.disable()
    redo_button.disable()

    render()


ui.run(
    title="aiPDFeditor",
    host="127.0.0.1",
    port=8080,
    reload=False,
    show=False,
)
