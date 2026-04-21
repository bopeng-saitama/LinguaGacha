from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from module.Data.Core.DataTypes import ExportPreviewChapterSnapshot
from module.Localizer.Localizer import Localizer
from widget.AppTable.AppTableModelBase import AppTableModelBase
from widget.AppTable.AppTableView import AppTableView
from widget.AppTable.ColumnSpec import ColumnSpec


class ExportPreviewChapterTable(AppTableView):
    """导出预览章节列表。"""

    chapter_selected = Signal(int)

    COL_TITLE: int = 0
    TABLE_MIN_ROWS: int = 12

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.column_specs: list[ColumnSpec[ExportPreviewChapterSnapshot]] = [
            ColumnSpec(
                header=Localizer.get().export_preview_col_chapter,
                width_mode=ColumnSpec.WidthMode.STRETCH,
                alignment=Qt.Alignment(Qt.AlignmentFlag.AlignVCenter)
                | Qt.AlignmentFlag.AlignLeft,
                display_getter=lambda row: row.title,
                tooltip_getter=lambda row: row.title,
            )
        ]
        self.table_model: AppTableModelBase[ExportPreviewChapterSnapshot] = (
            AppTableModelBase(
                self.ui_font,
                self.column_specs,
                row_key_getter=lambda row: row.chapter_id,
                parent=self,
            )
        )
        self.setModel(self.table_model)
        self.apply_column_specs(self.column_specs)
        self.set_readonly(True)
        self.itemSelectionChanged.connect(self.on_item_selection_changed)

    def set_chapters(
        self,
        chapters: tuple[ExportPreviewChapterSnapshot, ...],
    ) -> None:
        """用最新章节快照刷新列表。"""

        chapter_list = list(chapters)
        self.table_model.set_rows(chapter_list, min_rows=self.TABLE_MIN_ROWS)
        self.update_row_number_width(len(chapter_list))

    def select_chapter(self, index: int) -> None:
        """由页面统一驱动当前选中章节。"""

        if index < 0 or index >= len(self.table_model.rows):
            self.clearSelection()
            return

        model = self.model()
        if model is None:
            return

        model_index = model.index(index, self.COL_TITLE)
        if not model_index.isValid():
            return

        self.selectRow(index)
        self.scrollTo(model_index)

    def on_item_selection_changed(self) -> None:
        """把选择变化统一转成章节索引信号。"""

        row = self.get_current_source_row()
        if row < 0:
            return
        self.chapter_selected.emit(row)
