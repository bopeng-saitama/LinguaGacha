from __future__ import annotations

from PySide6.QtWidgets import QApplication

from widget.CustomTextEdit import CustomTextEdit
from widget.CustomTextViewer import CustomTextViewer


def test_set_line_spacing_percent_accepts_pyside_signature() -> None:
    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication([])

    text_edit = CustomTextEdit()
    text_edit.setPlainText("第一行\n第二行")
    text_edit.set_line_spacing_percent(180)

    if owns_app:
        app.quit()


def test_custom_text_viewer_line_spacing_changes_layout_height() -> None:
    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication([])

    text_viewer = CustomTextViewer()
    text_viewer.resize(400, 300)
    text_viewer.set_display_text("第一行\n第二行\n第三行")
    text_viewer.show()
    app.processEvents()

    layout = text_viewer.document().documentLayout()
    block = text_viewer.document().firstBlock()
    before_height = layout.blockBoundingRect(block).height()

    text_viewer.set_line_spacing_percent(220)
    app.processEvents()

    block = text_viewer.document().firstBlock()
    after_height = layout.blockBoundingRect(block).height()

    assert after_height > before_height

    if owns_app:
        app.quit()
