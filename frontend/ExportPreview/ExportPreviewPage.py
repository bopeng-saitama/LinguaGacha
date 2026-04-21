from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtCore import Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QGridLayout
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget
from qfluentwidgets import Action
from qfluentwidgets import CaptionLabel
from qfluentwidgets import FluentWindow
from qfluentwidgets import SimpleCardWidget
from qfluentwidgets import StrongBodyLabel

from base.Base import Base
from base.BaseIcon import BaseIcon
from frontend.ExportPreview.ExportPreviewChapterTable import ExportPreviewChapterTable
from frontend.ExportPreview.ExportPreviewReaderPane import ExportPreviewReaderPane
from frontend.ExportPreview.ExportPreviewReaderSettingsDialog import (
    ExportPreviewReaderSettingsDialog,
)
from module.Config import Config
from module.Data.Core.DataTypes import ExportPreviewChapterSnapshot
from module.Data.Core.DataTypes import ExportPreviewFileFormat
from module.Data.Core.DataTypes import ExportPreviewMode
from module.Data.Core.DataTypes import ExportPreviewReaderSettings
from module.Data.Core.DataTypes import ExportPreviewSnapshot
from module.Data.DataManager import DataManager
from module.Localizer.Localizer import Localizer
from widget.CommandBarCard import CommandBarCard


class ExportPreviewStatusCard(SimpleCardWidget):
    """顶部状态卡。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.root = QGridLayout(self)
        self.root.setContentsMargins(16, 16, 16, 16)
        self.root.setHorizontalSpacing(24)
        self.root.setVerticalSpacing(10)

        self.project_value = self.add_field(
            0, 0, Localizer.get().export_preview_status_project
        )
        self.format_value = self.add_field(
            0, 1, Localizer.get().export_preview_status_format
        )
        self.time_value = self.add_field(
            0, 2, Localizer.get().export_preview_status_time
        )
        self.mode_value = self.add_field(
            1, 0, Localizer.get().export_preview_status_mode
        )
        self.chapter_value = self.add_field(
            1, 1, Localizer.get().export_preview_status_chapters
        )
        self.state_value = self.add_field(
            1, 2, Localizer.get().export_preview_status_state
        )

    def add_field(self, row: int, column: int, title: str) -> StrongBodyLabel:
        """创建状态卡中的单个字段。"""

        field_widget = QWidget(self)
        field_layout = QVBoxLayout(field_widget)
        field_layout.setContentsMargins(0, 0, 0, 0)
        field_layout.setSpacing(4)
        field_layout.addWidget(CaptionLabel(title, field_widget))
        value_label = StrongBodyLabel("-", field_widget)
        field_layout.addWidget(value_label)
        self.root.addWidget(field_widget, row, column)
        return value_label


class ExportPreviewPage(Base, QWidget):
    """导出预览页面。"""

    snapshot_loaded = Signal(int, object)

    def __init__(self, text: str, window: FluentWindow) -> None:
        super().__init__(window)
        self.setObjectName(text.replace(" ", "-"))

        self.main_window = window
        self.current_snapshot: ExportPreviewSnapshot = self.build_empty_snapshot()
        self.current_mode: ExportPreviewMode = ExportPreviewMode.SOURCE
        self.current_chapter_index: int = -1
        self.current_reader_settings = ExportPreviewReaderSettings()
        self.load_token: int = 0
        self.pending_refresh: bool = True

        self.root = QVBoxLayout(self)
        self.root.setSpacing(8)
        self.root.setContentsMargins(24, 24, 24, 24)

        self.build_status_section()
        self.build_body_section()
        self.build_footer_section()

        self.snapshot_loaded.connect(self.on_snapshot_loaded_ui)

        self.subscribe(Base.Event.PROJECT_LOADED, self.on_project_changed)
        self.subscribe(Base.Event.PROJECT_UNLOADED, self.on_project_unloaded)
        self.subscribe(Base.Event.PROJECT_FILE_UPDATE, self.on_project_file_update)
        self.subscribe(Base.Event.EXPORT_PREVIEW_PROMPT, self.on_export_preview_prompt)

        self.apply_snapshot(self.current_snapshot)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self.pending_refresh:
            self.request_refresh()

    def build_status_section(self) -> None:
        self.status_card = ExportPreviewStatusCard(self)
        self.root.addWidget(self.status_card)

    def build_body_section(self) -> None:
        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(8)
        self.root.addLayout(body_layout, 1)

        self.chapter_card = SimpleCardWidget(self)
        self.chapter_card.setMinimumWidth(280)
        self.chapter_card.setMaximumWidth(360)
        chapter_layout = QVBoxLayout(self.chapter_card)
        chapter_layout.setContentsMargins(16, 16, 16, 16)
        chapter_layout.setSpacing(8)
        chapter_layout.addWidget(
            StrongBodyLabel(
                Localizer.get().export_preview_col_chapter, self.chapter_card
            )
        )

        self.chapter_table = ExportPreviewChapterTable(self.chapter_card)
        self.chapter_table.chapter_selected.connect(self.on_chapter_selected)
        chapter_layout.addWidget(self.chapter_table, 1)

        self.reader_pane = ExportPreviewReaderPane(self)

        body_layout.addWidget(self.chapter_card)
        body_layout.addWidget(self.reader_pane, 1)

    def build_footer_section(self) -> None:
        self.command_bar_card = CommandBarCard()
        self.command_bar_card.set_minimum_width(640)
        self.root.addWidget(self.command_bar_card)

        self.source_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.FILE_TEXT,
                Localizer.get().export_preview_mode_source,
                triggered=self.switch_to_source_mode,
            )
        )
        self.translated_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.BOOK_OPEN_TEXT,
                Localizer.get().export_preview_mode_translated,
                triggered=self.switch_to_translated_mode,
            )
        )
        self.bilingual_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.COLUMNS_2,
                Localizer.get().export_preview_mode_bilingual,
                triggered=self.switch_to_bilingual_mode,
            )
        )
        self.command_bar_card.add_separator()
        self.refresh_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.REFRESH_CW,
                Localizer.get().export_preview_action_refresh,
                triggered=self.request_refresh,
            )
        )
        self.reader_settings_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.SLIDERS_HORIZONTAL,
                Localizer.get().export_preview_action_reader_settings,
                triggered=self.open_reader_settings_dialog,
            )
        )
        self.open_output_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.FOLDER_OPEN,
                Localizer.get().export_preview_action_open_output,
                triggered=self.open_export_directory,
            )
        )
        self.command_bar_card.add_separator()
        self.previous_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.CHEVRON_UP,
                Localizer.get().export_preview_action_previous,
                triggered=self.go_previous_chapter,
            )
        )
        self.next_button = self.command_bar_card.add_action(
            Action(
                BaseIcon.CHEVRON_DOWN,
                Localizer.get().export_preview_action_next,
                triggered=self.go_next_chapter,
            )
        )

    def build_empty_snapshot(self) -> ExportPreviewSnapshot:
        """统一空快照，避免页面层散落空值分支。"""

        return ExportPreviewSnapshot(
            source_format=ExportPreviewFileFormat.NONE,
            current_mode=ExportPreviewMode.SOURCE,
            has_translation=False,
            latest_export_path="",
            latest_export_time="",
            reader_settings=ExportPreviewReaderSettings(),
            chapters=tuple(),
        )

    def request_refresh(self) -> None:
        """异步刷新导出预览快照。"""

        self.pending_refresh = True
        if not self.isVisible():
            return

        self.pending_refresh = False
        self.load_token += 1
        token = self.load_token

        def worker() -> None:
            snapshot = self.build_snapshot()
            self.snapshot_loaded.emit(token, snapshot)

        threading.Thread(target=worker, daemon=True).start()

    def build_snapshot(self) -> ExportPreviewSnapshot:
        """在后台线程读取导出预览快照。"""

        dm = DataManager.get()
        if not dm.is_loaded():
            return self.build_empty_snapshot()
        return dm.get_export_preview_snapshot(Config().load())

    def on_snapshot_loaded_ui(
        self,
        token: int,
        snapshot: object,
    ) -> None:
        """只接收最新一次刷新结果。"""

        if token != self.load_token:
            return
        if not isinstance(snapshot, ExportPreviewSnapshot):
            self.apply_snapshot(self.build_empty_snapshot())
            return
        self.apply_snapshot(snapshot)

    def apply_snapshot(self, snapshot: ExportPreviewSnapshot) -> None:
        """把新快照应用到 UI。"""

        self.current_snapshot = snapshot
        self.current_mode = self.resolve_next_mode(snapshot)
        self.current_reader_settings = snapshot.reader_settings
        self.chapter_table.set_chapters(snapshot.chapters)
        self.reader_pane.apply_reader_settings(snapshot.reader_settings)

        if snapshot.chapters:
            if self.current_chapter_index < 0 or self.current_chapter_index >= len(
                snapshot.chapters
            ):
                self.current_chapter_index = 0
            self.chapter_table.select_chapter(self.current_chapter_index)
        else:
            self.current_chapter_index = -1
            self.chapter_table.select_chapter(-1)

        self.update_status_card()
        self.update_reader()
        self.update_buttons()

    def resolve_next_mode(self, snapshot: ExportPreviewSnapshot) -> ExportPreviewMode:
        """刷新后尽量保持用户当前阅读模式。"""

        if not snapshot.has_translation:
            return ExportPreviewMode.SOURCE
        if self.current_mode == ExportPreviewMode.SOURCE:
            return snapshot.current_mode
        return self.current_mode

    def update_status_card(self) -> None:
        """同步顶部状态卡。"""

        lg_path = DataManager.get().get_lg_path()
        project_name = (
            Path(lg_path).stem if isinstance(lg_path, str) and lg_path else "-"
        )
        self.status_card.project_value.setText(project_name)
        self.status_card.format_value.setText(self.current_snapshot.source_format.value)
        self.status_card.time_value.setText(
            self.current_snapshot.latest_export_time or "-"
        )
        self.status_card.mode_value.setText(self.get_mode_text(self.current_mode))
        self.status_card.chapter_value.setText(str(len(self.current_snapshot.chapters)))
        self.status_card.state_value.setText(self.get_state_text(self.current_snapshot))

    def update_reader(self) -> None:
        """根据当前章节刷新正文。"""

        chapter: ExportPreviewChapterSnapshot | None = None
        if 0 <= self.current_chapter_index < len(self.current_snapshot.chapters):
            chapter = self.current_snapshot.chapters[self.current_chapter_index]
        self.reader_pane.set_chapter(chapter, mode=self.current_mode)

    def update_buttons(self) -> None:
        """同步命令栏按钮状态。"""

        has_translation = self.current_snapshot.has_translation
        has_chapters = len(self.current_snapshot.chapters) > 0
        has_previous = self.current_chapter_index > 0
        has_next = (
            has_chapters
            and self.current_chapter_index >= 0
            and self.current_chapter_index < len(self.current_snapshot.chapters) - 1
        )

        self.translated_button.setEnabled(has_translation)
        self.bilingual_button.setEnabled(has_translation)
        self.open_output_button.setEnabled(
            bool(self.current_snapshot.latest_export_path)
        )
        self.previous_button.setEnabled(has_previous)
        self.next_button.setEnabled(has_next)

    def get_mode_text(self, mode: ExportPreviewMode) -> str:
        """把模式枚举映射成界面文案。"""

        if mode == ExportPreviewMode.TRANSLATED:
            return Localizer.get().export_preview_mode_translated
        if mode == ExportPreviewMode.BILINGUAL:
            return Localizer.get().export_preview_mode_bilingual
        return Localizer.get().export_preview_mode_source

    def get_state_text(self, snapshot: ExportPreviewSnapshot) -> str:
        """把当前快照状态映射成界面摘要。"""

        if snapshot.has_translation:
            return Localizer.get().export_preview_state_translated_ready
        return Localizer.get().export_preview_state_source_only

    def switch_to_source_mode(self) -> None:
        self.current_mode = ExportPreviewMode.SOURCE
        self.update_status_card()
        self.update_reader()

    def switch_to_translated_mode(self) -> None:
        if not self.current_snapshot.has_translation:
            return
        self.current_mode = ExportPreviewMode.TRANSLATED
        self.update_status_card()
        self.update_reader()

    def switch_to_bilingual_mode(self) -> None:
        if not self.current_snapshot.has_translation:
            return
        self.current_mode = ExportPreviewMode.BILINGUAL
        self.update_status_card()
        self.update_reader()

    def on_chapter_selected(self, index: int) -> None:
        """章节选择变更后刷新正文。"""

        self.current_chapter_index = index
        self.update_reader()
        self.update_buttons()

    def go_previous_chapter(self) -> None:
        """跳到上一章。"""

        if self.current_chapter_index <= 0:
            return
        self.current_chapter_index -= 1
        self.chapter_table.select_chapter(self.current_chapter_index)
        self.update_reader()
        self.update_buttons()

    def go_next_chapter(self) -> None:
        """跳到下一章。"""

        if self.current_chapter_index >= len(self.current_snapshot.chapters) - 1:
            return
        self.current_chapter_index += 1
        self.chapter_table.select_chapter(self.current_chapter_index)
        self.update_reader()
        self.update_buttons()

    def open_export_directory(self) -> None:
        """打开最近一次导出目录。"""

        output_path = self.current_snapshot.latest_export_path
        if not output_path:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(output_path))

    def open_reader_settings_dialog(self) -> None:
        """打开阅读设置弹窗。"""

        if not DataManager.get().is_loaded():
            return

        dialog = ExportPreviewReaderSettingsDialog(
            self.main_window,
            self.current_reader_settings,
        )
        dialog.settings_changed.connect(self.on_reader_settings_changed)
        dialog.exec()

    def on_reader_settings_changed(self, settings: object) -> None:
        """保存并立即应用阅读设置。"""

        if not isinstance(settings, ExportPreviewReaderSettings):
            return

        self.current_reader_settings = settings
        DataManager.get().set_export_preview_reader_settings(settings)
        self.reader_pane.apply_reader_settings(settings)

    def on_project_changed(self, event: Base.Event, data: dict) -> None:
        del event
        del data
        self.request_refresh()

    def on_project_unloaded(self, event: Base.Event, data: dict) -> None:
        del event
        del data
        self.pending_refresh = False
        self.apply_snapshot(self.build_empty_snapshot())

    def on_project_file_update(self, event: Base.Event, data: dict) -> None:
        del event
        del data
        self.request_refresh()

    def on_export_preview_prompt(self, event: Base.Event, data: dict) -> None:
        del event
        del data
        self.request_refresh()
