from __future__ import annotations

from html import escape

from PySide6.QtCore import QEvent
from PySide6.QtCore import QObject
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont
from qfluentwidgets import TextEdit
from qfluentwidgets import isDarkTheme
from qfluentwidgets import qconfig
from qfluentwidgets import themeColor


class CustomTextViewer(TextEdit):
    """只读阅读控件。

    导出预览页需要可生效的行间距设置，而 QPlainTextEdit 的块格式行高
    不会真正影响排版，因此这里改用富文本只读控件承载阅读体验。
    """

    # 深色主题颜色
    DARK_BG_READONLY = "rgba(255, 255, 255, 0.05)"
    DARK_TEXT_READONLY = "rgba(255, 255, 255, 0.5)"

    # 浅色主题颜色
    LIGHT_BG_READONLY = "rgba(0, 0, 0, 0.04)"
    LIGHT_TEXT_READONLY = "rgba(0, 0, 0, 0.5)"

    # 默认字体回落: 系统 UI → 各平台 → CJK → 通用
    FONT_DEFAULT = (
        "system-ui, "
        "'Segoe UI', "
        "'-apple-system', 'SF Pro Text', 'Helvetica Neue', "
        "'Ubuntu', 'Noto Sans', "
        "'Microsoft YaHei', 'PingFang SC', "
        "'Hiragino Sans', 'Meiryo', "
        "sans-serif"
    )

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

        self.font_pixel_size: int | None = None
        self.line_spacing_percent: int | None = None
        self.read_only_bg_light_override: str | None = None
        self.read_only_bg_dark_override: str | None = None
        self.display_text: str = ""

        self.setReadOnly(True)
        self.update_style()
        self.installEventFilter(self)

        qconfig.themeChangedFinished.connect(self.refresh_style)
        self.destroyed.connect(self.disconnect_signals)

    def disconnect_signals(self) -> None:
        """断开全局信号连接，避免控件销毁后残留回调。"""

        try:
            qconfig.themeChangedFinished.disconnect(self.refresh_style)
        except TypeError, RuntimeError:
            # Qt 对象销毁或重复断开连接时可能抛异常，可忽略。
            pass

    def eventFilter(self, watched: QObject | None, event: QEvent | None) -> bool:
        """在控件显示时补一次样式与内容，避免主题初始化顺序影响首帧。"""

        if watched is self and event is not None:
            if event.type() == QEvent.Type.Show:
                self.update_style()
                self.refresh_document()
        return super().eventFilter(watched, event)

    def refresh_style(self) -> None:
        """主题切换后一帧刷新样式，避免被全局 QSS 覆盖。"""

        QTimer.singleShot(0, self.update_style)

    def set_font_pixel_size(self, size: int | None) -> None:
        """设置阅读字体大小并重建文档样式。"""

        self.font_pixel_size = size
        font = QFont(self.font())
        if isinstance(size, int) and size > 0:
            font.setPixelSize(size)
        self.setFont(font)
        self.document().setDefaultFont(font)
        self.refresh_document()

    def set_line_spacing_percent(self, percent: int | None) -> None:
        """设置阅读行间距百分比并重建富文本。"""

        self.line_spacing_percent = percent
        self.refresh_document()

    def set_read_only_background_override(
        self,
        *,
        light: str | None,
        dark: str | None,
    ) -> None:
        """设置阅读背景覆盖色。"""

        self.read_only_bg_light_override = light
        self.read_only_bg_dark_override = dark
        self.update_style()

    def set_display_text(self, text: str) -> None:
        """设置当前阅读文本。

        这里统一转成富文本段落，确保行间距通过 CSS 真正参与排版。
        """

        self.display_text = text
        self.refresh_document()

    def refresh_document(self) -> None:
        """按当前设置重新渲染富文本文档。"""

        html = self.build_html(self.display_text)
        self.setHtml(html)
        self.document().setDefaultFont(self.font())

    def build_html(self, text: str) -> str:
        """把纯文本安全转换为阅读富文本。"""

        line_spacing = self.line_spacing_percent or 160
        escaped_text = escape(text)
        if not escaped_text:
            escaped_text = "&nbsp;"
        escaped_text = escaped_text.replace("\n", "<br/>")

        return (
            "<html><head><style>"
            "html, body { margin: 0; padding: 0; background: transparent; }"
            f"body {{ line-height: {line_spacing}%; }}"
            "p { margin: 0; }"
            "</style></head><body>"
            f"<p>{escaped_text}</p>"
            "</body></html>"
        )

    def update_style(self) -> None:
        """同步只读阅读器外观，保持与现有工具页风格一致。"""

        is_dark = isDarkTheme()
        theme_color = themeColor().name()
        padding = 10

        if is_dark:
            bg_color = self.read_only_bg_dark_override or self.DARK_BG_READONLY
            color = self.DARK_TEXT_READONLY
        else:
            bg_color = self.read_only_bg_light_override or self.LIGHT_BG_READONLY
            color = self.LIGHT_TEXT_READONLY

        self.setStyleSheet(f"""
            CustomTextViewer,
            CustomTextViewer TextEdit,
            CustomTextViewer QTextEdit {{
                background-color: {bg_color};
                border: 1px solid transparent;
                border-radius: 6px;
                color: {color};
                font-family: {self.FONT_DEFAULT};
                padding: {padding}px;
                selection-background-color: {theme_color};
            }}
            CustomTextViewer QTextEdit::viewport {{
                background-color: {bg_color};
            }}
            CustomTextViewer:hover,
            CustomTextViewer TextEdit:hover,
            CustomTextViewer QTextEdit:hover,
            CustomTextViewer:focus,
            CustomTextViewer TextEdit:focus,
            CustomTextViewer QTextEdit:focus {{
                border: 1px solid transparent;
                background-color: {bg_color};
            }}
        """)
