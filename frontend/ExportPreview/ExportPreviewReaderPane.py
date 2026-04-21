from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget
from qfluentwidgets import CaptionLabel
from qfluentwidgets import SimpleCardWidget
from qfluentwidgets import StrongBodyLabel

from module.Data.Core.DataTypes import ExportPreviewBackgroundStyle
from module.Data.Core.DataTypes import ExportPreviewChapterSnapshot
from module.Data.Core.DataTypes import ExportPreviewMode
from module.Data.Core.DataTypes import ExportPreviewReaderSettings
from module.Localizer.Localizer import Localizer
from widget.CustomTextViewer import CustomTextViewer


class ExportPreviewReaderPane(QWidget):
    """右侧正文阅读区。"""

    BACKGROUND_STYLE_MAP: dict[
        ExportPreviewBackgroundStyle,
        tuple[str | None, str | None],
    ] = {
        ExportPreviewBackgroundStyle.AUTO: (None, None),
        ExportPreviewBackgroundStyle.PAPER: (
            "rgba(245, 238, 220, 0.92)",
            "rgba(120, 102, 73, 0.26)",
        ),
        ExportPreviewBackgroundStyle.MIST: (
            "rgba(228, 236, 244, 0.94)",
            "rgba(85, 101, 119, 0.32)",
        ),
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.current_mode: ExportPreviewMode = ExportPreviewMode.SOURCE
        self.reader_settings = ExportPreviewReaderSettings()

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(8)

        self.chapter_title = StrongBodyLabel("", self)
        self.root.addWidget(self.chapter_title)

        self.content_layout = QHBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(8)
        self.root.addLayout(self.content_layout, 1)

        self.source_card, self.source_text = self.build_reader_card(
            Localizer.get().table_col_source
        )
        self.translated_card, self.translated_text = self.build_reader_card(
            Localizer.get().table_col_translation
        )

        self.content_layout.addWidget(self.source_card, 1)
        self.content_layout.addWidget(self.translated_card, 1)
        self.apply_reader_settings(self.reader_settings)

    def build_reader_card(
        self,
        title: str,
    ) -> tuple[SimpleCardWidget, CustomTextViewer]:
        """创建单栏阅读卡片。"""

        card = SimpleCardWidget(self)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        layout.addWidget(CaptionLabel(title, card))

        text_edit = CustomTextViewer(card)
        layout.addWidget(text_edit, 1)
        return card, text_edit

    def set_chapter(
        self,
        chapter: ExportPreviewChapterSnapshot | None,
        *,
        mode: ExportPreviewMode,
    ) -> None:
        """根据当前章节和阅读模式刷新正文。"""

        self.current_mode = mode
        self.chapter_title.setText(chapter.title if chapter is not None else "")

        source_text = self.build_text(
            chapter.source_text_blocks if chapter is not None else tuple(),
            Localizer.get().export_preview_reader_empty_source,
        )
        translated_text = self.build_text(
            chapter.translated_text_blocks if chapter is not None else tuple(),
            Localizer.get().export_preview_reader_empty_translated,
        )

        self.source_text.set_display_text(source_text)
        self.translated_text.set_display_text(translated_text)

        if mode == ExportPreviewMode.SOURCE:
            self.source_card.setVisible(True)
            self.translated_card.setVisible(False)
        elif mode == ExportPreviewMode.TRANSLATED:
            self.source_card.setVisible(False)
            self.translated_card.setVisible(True)
        else:
            self.source_card.setVisible(True)
            self.translated_card.setVisible(True)

        self.apply_reader_settings(self.reader_settings)

    def apply_reader_settings(self, settings: ExportPreviewReaderSettings) -> None:
        """把阅读设置同步到两个阅读文本框。"""

        self.reader_settings = settings
        light_bg, dark_bg = self.BACKGROUND_STYLE_MAP.get(
            settings.background_style,
            self.BACKGROUND_STYLE_MAP[ExportPreviewBackgroundStyle.AUTO],
        )
        for text_edit in (self.source_text, self.translated_text):
            text_edit.set_font_pixel_size(settings.font_size)
            text_edit.set_line_spacing_percent(settings.line_spacing)
            text_edit.set_read_only_background_override(
                light=light_bg,
                dark=dark_bg,
            )

    def build_text(self, blocks: tuple[str, ...], empty_text: str) -> str:
        """把段落块拼回可阅读文本。"""

        if blocks:
            return "\n".join(blocks)
        return empty_text
