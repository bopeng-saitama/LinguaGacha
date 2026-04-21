from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget
from qfluentwidgets import ComboBox
from qfluentwidgets import MessageBoxBase
from qfluentwidgets import SingleDirectionScrollArea
from qfluentwidgets import SpinBox

from module.Data.Core.DataTypes import ExportPreviewBackgroundStyle
from module.Data.Core.DataTypes import ExportPreviewReaderSettings
from module.Localizer.Localizer import Localizer
from widget.SettingCard import SettingCard


class ExportPreviewReaderSettingsDialog(MessageBoxBase):
    """导出预览阅读设置弹窗。"""

    settings_changed = Signal(object)

    def __init__(
        self,
        parent: QWidget,
        settings: ExportPreviewReaderSettings,
    ) -> None:
        super().__init__(parent=parent)

        self.current_settings = settings

        self.widget.setFixedSize(720, 420)
        self.yesButton.setText(Localizer.get().close)
        self.cancelButton.hide()

        self.viewLayout.setContentsMargins(0, 0, 0, 0)

        self.scroll_area = SingleDirectionScrollArea(
            self,
            orient=Qt.Orientation.Vertical,
        )
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.enableTransparentBackground()
        self.viewLayout.addWidget(self.scroll_area)

        self.content_widget = QWidget(self)
        self.content_widget.setStyleSheet("QWidget { background: transparent; }")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setSpacing(8)
        self.content_layout.setContentsMargins(24, 24, 24, 24)
        self.scroll_area.setWidget(self.content_widget)

        self.build_font_size_card()
        self.build_line_spacing_card()
        self.build_background_card()
        self.content_layout.addStretch(1)

    def build_font_size_card(self) -> None:
        """构建字体大小设置卡。"""

        card = SettingCard(
            title=Localizer.get().export_preview_reader_setting_font_size_title,
            description=Localizer.get().export_preview_reader_setting_font_size_content,
            parent=self,
        )
        spin_box = SpinBox(card)
        spin_box.setRange(12, 36)
        spin_box.setValue(self.current_settings.font_size)
        spin_box.valueChanged.connect(
            lambda value, target=spin_box: self.on_font_size_changed(target.value())
        )
        card.add_right_widget(spin_box)
        self.content_layout.addWidget(card)

    def build_line_spacing_card(self) -> None:
        """构建行间距设置卡。"""

        card = SettingCard(
            title=Localizer.get().export_preview_reader_setting_line_spacing_title,
            description=Localizer.get().export_preview_reader_setting_line_spacing_content,
            parent=self,
        )
        spin_box = SpinBox(card)
        spin_box.setRange(120, 240)
        spin_box.setSingleStep(10)
        spin_box.setValue(self.current_settings.line_spacing)
        spin_box.valueChanged.connect(
            lambda value, target=spin_box: self.on_line_spacing_changed(target.value())
        )
        card.add_right_widget(spin_box)
        self.content_layout.addWidget(card)

    def build_background_card(self) -> None:
        """构建背景风格设置卡。"""

        card = SettingCard(
            title=Localizer.get().export_preview_reader_setting_background_title,
            description=Localizer.get().export_preview_reader_setting_background_content,
            parent=self,
        )
        combo_box = ComboBox(card)
        combo_box.addItems(
            [
                Localizer.get().export_preview_reader_background_auto,
                Localizer.get().export_preview_reader_background_paper,
                Localizer.get().export_preview_reader_background_mist,
            ]
        )

        style_to_index = {
            ExportPreviewBackgroundStyle.AUTO: 0,
            ExportPreviewBackgroundStyle.PAPER: 1,
            ExportPreviewBackgroundStyle.MIST: 2,
        }
        combo_box.setCurrentIndex(
            style_to_index[self.current_settings.background_style]
        )
        combo_box.currentIndexChanged.connect(
            lambda index, target=combo_box: self.on_background_changed(
                target.currentIndex()
            )
        )
        card.add_right_widget(combo_box)
        self.content_layout.addWidget(card)

    def on_font_size_changed(self, value: int) -> None:
        """更新字体大小并广播。"""

        self.current_settings = ExportPreviewReaderSettings(
            font_size=value,
            line_spacing=self.current_settings.line_spacing,
            background_style=self.current_settings.background_style,
        )
        self.settings_changed.emit(self.current_settings)

    def on_line_spacing_changed(self, value: int) -> None:
        """更新行间距并广播。"""

        self.current_settings = ExportPreviewReaderSettings(
            font_size=self.current_settings.font_size,
            line_spacing=value,
            background_style=self.current_settings.background_style,
        )
        self.settings_changed.emit(self.current_settings)

    def on_background_changed(self, index: int) -> None:
        """更新背景风格并广播。"""

        background_style = ExportPreviewBackgroundStyle.AUTO
        if index == 1:
            background_style = ExportPreviewBackgroundStyle.PAPER
        elif index == 2:
            background_style = ExportPreviewBackgroundStyle.MIST

        self.current_settings = ExportPreviewReaderSettings(
            font_size=self.current_settings.font_size,
            line_spacing=self.current_settings.line_spacing,
            background_style=background_style,
        )
        self.settings_changed.emit(self.current_settings)
