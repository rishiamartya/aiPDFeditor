import inspect
from pathlib import Path

import pymupdf
from nicegui import ui, run

from engine.document_engine import (
    detect_tables,
    replace_cell,
    detect_images,
    replace_image,
    remove_image,
    image_occurrences,
    searchable_pdf,
    export_word,
    save_project,
    list_projects,
)


def install_document_tools(state, render, snapshot, restore):

    def ready():
        if state["doc"] is None:
            ui.notify("Open a PDF first", type="warning")
            return False

        return True

    def commit(previous):
        state["undo"].append(previous)
        state["undo"] = state["undo"][-30:]
        state["redo"].clear()
        render()

    def tables():
        if not ready():
            return

        page = state["doc"][state["page"]]

        try:
            found = detect_tables(page)

        except Exception as error:
            ui.notify(str(error), type="negative")
            return

        if not found:
            ui.notify(
                "No tables detected on this page",
                type="warning",
            )
            return

        page_number = state["page"]
        original_doc = state["doc"]

        with ui.dialog() as dialog:
            with ui.card().style(
                "width: 1100px; max-width: 95vw;"
                "max-height: 90vh; overflow: auto;"
            ):
                ui.label(
                    f"Detected tables: {len(found)}"
                ).classes("text-xl font-bold")

                fields = []

                for index, table in enumerate(found):
                    ui.label(
                        f'Table {index + 1}: '
                        f'{table["rows"]} rows × '
                        f'{table["cols"]} columns'
                    ).classes("font-bold")

                    with ui.element("div").style(
                        "display: grid;"
                        f'grid-template-columns: repeat('
                        f'{table["cols"]}, minmax(90px, 1fr));'
                        "gap: 2px; width: 100%;"
                    ):
                        for cell in table["cells"]:

                            field = ui.textarea(
                                value=cell["text"]
                            ).props(
                                "outlined dense autogrow"
                            ).style(
                                f'grid-row: {cell["row"] + 1};'
                                f'grid-column: {cell["col"] + 1};'
                                "width: 100%;"
                            )

                            fields.append((cell, field))

                def apply():
                    if (
                        state["doc"] is not original_doc
                        or state["page"] != page_number
                    ):
                        ui.notify(
                            "Document changed. Reopen table editor.",
                            type="warning",
                        )
                        return

                    previous = snapshot()

                    try:
                        target = state["doc"][page_number]
                        count = 0

                        for cell, field in fields:
                            text = field.value or ""

                            if text != cell["text"]:
                                replace_cell(
                                    target, cell, text
                                )
                                count += 1

                        if count:
                            commit(previous)

                        dialog.close()

                        ui.notify(
                            f"{count} cells updated",
                            type="positive",
                        )

                    except Exception as error:
                        restore(previous)

                        ui.notify(
                            str(error),
                            type="negative",
                        )

                with ui.row():
                    ui.button(
                        "Cancel",
                        on_click=dialog.close,
                    ).props("flat")

                    ui.button(
                        "Apply Table Changes",
                        on_click=apply,
                    )

        dialog.open()

    def images():
        if not ready():
            return

        page_number = state["page"]
        original_doc = state["doc"]
        page = original_doc[page_number]

        found = detect_images(page)

        if not found:
            ui.notify(
                "No editable raster images detected",
                type="warning",
            )
            return

        with ui.dialog() as dialog:
            with ui.card().style(
                "width: 650px; max-width: 95vw;"
                "max-height: 90vh; overflow: auto;"
            ):
                ui.label(
                    "Image Manager"
                ).classes("text-xl font-bold")

                for index, image in enumerate(found):

                    with ui.card().classes("w-full"):

                        ui.label(
                            f'Image {index + 1} — '
                            f'{image["width"]} × '
                            f'{image["height"]} px'
                        )

                        import base64

                        pix = pymupdf.Pixmap(
                            original_doc,
                            image["xref"],
                        )

                        if pix.n > 4:
                            pix = pymupdf.Pixmap(
                                pymupdf.csRGB, pix
                            )

                        preview = base64.b64encode(
                            pix.tobytes("png")
                        ).decode()

                        ui.image(
                            f"data:image/png;base64,{preview}"
                        ).style(
                            "max-height: 160px;"
                            "object-fit: contain;"
                        )

                        async def upload(e, item=image):

                            if state["doc"] is not original_doc:
                                return

                            previous = snapshot()

                            try:
                                if image_occurrences(
                                    original_doc,
                                    item["xref"],
                                ) > 1:
                                    raise ValueError(
                                        "Shared image resource. "
                                        "Replacement blocked to "
                                        "protect other occurrences."
                                    )

                                if hasattr(e, "file"):
                                    data = e.file.read()

                                    if inspect.isawaitable(data):
                                        data = await data
                                else:
                                    data = e.content.read()

                                replace_image(
                                    original_doc[page_number],
                                    item,
                                    data,
                                )

                                commit(previous)
                                dialog.close()

                                ui.notify(
                                    "Image replaced",
                                    type="positive",
                                )

                            except Exception as error:
                                restore(previous)
                                dialog.close()

                                ui.notify(
                                    str(error),
                                    type="negative",
                                )

                        def remove(item=image):

                            if state["doc"] is not original_doc:
                                return

                            previous = snapshot()

                            try:
                                if image_occurrences(
                                    original_doc,
                                    item["xref"],
                                ) > 1:
                                    raise ValueError(
                                        "Shared image resource. "
                                        "Removal blocked."
                                    )

                                remove_image(
                                    original_doc[page_number],
                                    item,
                                )

                                commit(previous)
                                dialog.close()

                                ui.notify("Image removed")

                            except Exception as error:
                                restore(previous)
                                dialog.close()

                                ui.notify(
                                    str(error),
                                    type="negative",
                                )

                        ui.upload(
                            label="Replace image",
                            auto_upload=True,
                            on_upload=upload,
                            max_file_size=20 * 1024 * 1024,
                        ).props(
                            'accept="image/*"'
                        ).classes("w-full")

                        ui.button(
                            "Remove Image",
                            icon="delete",
                            on_click=remove,
                        ).props("flat color=negative")

                ui.button(
                    "Close",
                    on_click=dialog.close,
                )

        dialog.open()

    async def ocr():
        if not ready():
            return

        original = state["doc"]
        index = state["page"]

        if original[index].get_text().strip():
            ui.notify(
                "Native text already exists. "
                "OCR is intended for scanned pages.",
                type="warning",
            )
            return

        previous = snapshot()

        def process(data, page_number):
            with pymupdf.open(
                stream=data, filetype="pdf"
            ) as source:

                result = searchable_pdf(
                    source[page_number]
                )

                with pymupdf.open(
                    stream=result,
                    filetype="pdf",
                ) as scanned:

                    source.delete_page(page_number)

                    source.insert_pdf(
                        scanned,
                        start_at=page_number,
                    )

                return source.tobytes()

        ui.notify("Running OCR at 300 DPI...")

        try:
            result = await run.io_bound(
                process, previous, index
            )

            if state["doc"] is not original:
                return

            if snapshot() != previous:
                ui.notify(
                    "Document changed during OCR.",
                    type="warning",
                )
                return

            restore(result)
            commit(previous)

            ui.notify(
                "Searchable OCR page created",
                type="positive",
            )

        except Exception as error:
            ui.notify(str(error), type="negative")

    async def word():
        if not ready():
            return

        data = snapshot()
        name = Path(state["filename"]).stem

        def process(pdf):
            with pymupdf.open(
                stream=pdf, filetype="pdf"
            ) as source:
                return export_word(source)

        ui.notify("Reconstructing editable Word document...")

        try:
            result = await run.io_bound(
                process, data
            )

            ui.download(
                result,
                filename=f"{name}_editable.docx",
                media_type=(
                    "application/vnd.openxmlformats-"
                    "officedocument.wordprocessingml.document"
                ),
            )

            ui.notify(
                "Editable Word document generated",
                type="positive",
            )

        except Exception as error:
            ui.notify(str(error), type="negative")

    def save():
        if not ready():
            return

        try:
            project = save_project(
                state["doc"],
                state["filename"],
            )

            ui.notify(
                f"Project saved: {project}",
                type="positive",
            )

        except Exception as error:
            ui.notify(str(error), type="negative")

    def recover():
        projects = list_projects()

        if not projects:
            ui.notify("No saved projects")
            return

        with ui.dialog() as dialog:
            with ui.card().classes("w-96"):

                ui.label(
                    "Saved Projects"
                ).classes("text-xl font-bold")

                for project in projects:

                    def load(item=project):
                        try:
                            document = pymupdf.open(
                                item["path"]
                            )

                            data = document.tobytes()
                            document.close()

                            new_doc = pymupdf.open(
                                stream=data,
                                filetype="pdf",
                            )

                            if state["doc"] is not None:
                                state["doc"].close()

                            state.update(
                                doc=new_doc,
                                filename=item["filename"],
                                page=0,
                                zoom=1.0,
                                selected=None,
                                inline=None,
                                undo=[],
                                redo=[],
                            )

                            dialog.close()
                            render()

                            ui.notify(
                                "Project recovered",
                                type="positive",
                            )

                        except Exception as error:
                            ui.notify(
                                str(error),
                                type="negative",
                            )

                    ui.button(
                        project["filename"],
                        icon="description",
                        on_click=load,
                    ).props("flat").classes("w-full")

                ui.button(
                    "Close",
                    on_click=dialog.close,
                )

        dialog.open()

    for icon, label, callback in [
        ("table_chart", "Edit Tables", tables),
        ("image", "Edit Images", images),
        ("document_scanner", "OCR Scan", ocr),
        ("auto_awesome", "Reconstruct DOCX", word),
        ("description", "Export Word", word),
        ("save", "Save Project", save),
        ("folder_open", "Recover Project", recover),
    ]:
        ui.button(
            label,
            icon=icon,
            on_click=callback,
        ).props("flat").classes("w-full")
