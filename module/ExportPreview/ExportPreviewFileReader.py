from __future__ import annotations

import re
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from typing import ClassVar
from zipfile import ZipFile

from module.Data.Core.DataTypes import ExportPreviewFileFormat
from module.Data.Core.DataTypes import ExportPreviewRawChapter
from module.Text.TextHelper import TextHelper


class ExportPreviewHTMLTextParser(HTMLParser):
    """把 EPUB HTML 页面收敛为纯文本段落。

    第一版预览只需要稳定拿到文本内容，不在这里做复杂样式保真。
    """

    BLOCK_TAGS: ClassVar[frozenset[str]] = frozenset(
        {"p", "div", "section", "article", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
    )

    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[str] = []
        self.current_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        if tag in self.BLOCK_TAGS and self.current_parts:
            self.flush_current_block()

    def handle_endtag(self, tag: str) -> None:
        if tag in self.BLOCK_TAGS:
            self.flush_current_block()

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self.current_parts.append(text)

    def flush_current_block(self) -> None:
        """在块级边界统一收口，避免正文被拆成过细碎片。"""

        text = "".join(self.current_parts).strip()
        self.current_parts.clear()
        if text:
            self.blocks.append(text)

    def get_blocks(self) -> tuple[str, ...]:
        self.flush_current_block()
        return tuple(self.blocks)


class ExportPreviewFileReader:
    """把导出文件解析成稳定章节数据。

    页面层只关心章节和段落，本类负责屏蔽 TXT / MD / EPUB 的差异。
    """

    TXT_TITLE_PATTERNS: ClassVar[tuple[re.Pattern[str], ...]] = (
        re.compile(r"^\s*(序章|终章|終章|尾声|尾聲|后记|後記|番外|附录|附錄)\s*$"),
        re.compile(
            r"^\s*第[0-9０-９一二三四五六七八九十百千零〇两兩上中下壹贰叁肆伍陆柒捌玖拾佰仟]+[章节節话話回卷部篇]\s*.*$"
        ),
        re.compile(r"^\s*(プロローグ|エピローグ|あとがき)\s*$"),
    )
    MD_TITLE_PATTERN: ClassVar[re.Pattern[str]] = re.compile(
        r"^\s{0,3}#{1,6}\s+(.+?)\s*$"
    )
    EPUB_TEXT_SUFFIXES: ClassVar[tuple[str, ...]] = (".xhtml", ".html", ".htm")

    def read_from_bytes(
        self,
        *,
        rel_path: str,
        content: bytes,
        chapter_fallback_title: str | None = None,
    ) -> tuple[ExportPreviewRawChapter, ...]:
        """按文件扩展名选择解析策略。

        统一入口可以让服务层不用直接知道文件格式细节。
        """

        file_format = self.get_file_format(rel_path)
        fallback_title = chapter_fallback_title or self.build_fallback_title(rel_path)

        if file_format == ExportPreviewFileFormat.TXT:
            return self.read_txt(
                self.decode_text(content),
                chapter_fallback_title=fallback_title,
            )
        if file_format == ExportPreviewFileFormat.MD:
            return self.read_md(
                self.decode_text(content),
                chapter_fallback_title=fallback_title,
            )
        if file_format == ExportPreviewFileFormat.EPUB:
            return self.read_epub(content, chapter_fallback_title=fallback_title)
        return (ExportPreviewRawChapter(title=fallback_title, text_blocks=tuple()),)

    def get_file_format(self, rel_path: str) -> ExportPreviewFileFormat:
        """统一识别导出预览支持的文件类型。"""

        suffix = Path(rel_path).suffix.lower()
        if suffix == ".txt":
            return ExportPreviewFileFormat.TXT
        if suffix == ".md":
            return ExportPreviewFileFormat.MD
        if suffix == ".epub":
            return ExportPreviewFileFormat.EPUB
        return ExportPreviewFileFormat.NONE

    def build_fallback_title(self, rel_path: str) -> str:
        """没有可靠章节标题时，回退到文件名作为导航标题。"""

        title = Path(rel_path).stem.strip()
        if title:
            return title
        return "正文"

    def decode_text(self, content: bytes) -> str:
        """统一文本解码，避免页面层重复处理编码探测。"""

        encoding = TextHelper.get_encoding(content=content, add_sig_to_utf8=True)
        return content.decode(encoding)

    def read_txt(
        self,
        text: str,
        *,
        chapter_fallback_title: str,
    ) -> tuple[ExportPreviewRawChapter, ...]:
        """按中日文小说常见章标题切分 TXT。

        如果没有检测到标题，就保留为整本单章，避免误切章节。
        """

        lines = text.splitlines()
        chapters: list[ExportPreviewRawChapter] = []
        current_title: str | None = None
        current_blocks: list[str] = []

        for line in lines:
            if self.is_txt_chapter_title(line):
                if current_title is not None or current_blocks:
                    chapters.append(
                        ExportPreviewRawChapter(
                            title=current_title or chapter_fallback_title,
                            text_blocks=tuple(current_blocks),
                        )
                    )
                current_title = line.strip()
                current_blocks = []
                continue

            if current_title is None:
                current_title = chapter_fallback_title
            current_blocks.append(line)

        if current_title is None:
            current_title = chapter_fallback_title
        chapters.append(
            ExportPreviewRawChapter(
                title=current_title,
                text_blocks=tuple(current_blocks),
            )
        )
        return tuple(chapters)

    def is_txt_chapter_title(self, line: str) -> bool:
        """只识别非常高置信度的中日文章节标题，降低误判。"""

        stripped = line.strip()
        if not stripped:
            return False
        return any(pattern.match(stripped) for pattern in self.TXT_TITLE_PATTERNS)

    def read_md(
        self,
        text: str,
        *,
        chapter_fallback_title: str,
    ) -> tuple[ExportPreviewRawChapter, ...]:
        """按 Markdown 标题切章节。

        第一版只需要稳定标题导航，因此按标题顺序切分即可。
        """

        lines = text.splitlines()
        chapters: list[ExportPreviewRawChapter] = []
        current_title: str | None = None
        current_blocks: list[str] = []

        for line in lines:
            match = self.MD_TITLE_PATTERN.match(line)
            if match:
                if current_title is not None or current_blocks:
                    chapters.append(
                        ExportPreviewRawChapter(
                            title=current_title or chapter_fallback_title,
                            text_blocks=tuple(current_blocks),
                        )
                    )
                current_title = match.group(1).strip()
                current_blocks = []
                continue

            if current_title is None:
                current_title = chapter_fallback_title
            current_blocks.append(line)

        if current_title is None:
            current_title = chapter_fallback_title
        chapters.append(
            ExportPreviewRawChapter(
                title=current_title,
                text_blocks=tuple(current_blocks),
            )
        )
        return tuple(chapters)

    def read_epub(
        self,
        content: bytes,
        *,
        chapter_fallback_title: str,
    ) -> tuple[ExportPreviewRawChapter, ...]:
        """从 EPUB 文档中提取按页面划分的章节文本。

        第一版优先保证稳健：能从常见 XHTML 页面拿到标题和文本即可。
        """

        try:
            with ZipFile(BytesIO(content)) as archive:
                page_names = [
                    name
                    for name in archive.namelist()
                    if Path(name).suffix.lower() in self.EPUB_TEXT_SUFFIXES
                ]
                chapters: list[ExportPreviewRawChapter] = []
                for order_index, name in enumerate(sorted(page_names)):
                    page_text = archive.read(name).decode("utf-8", errors="ignore")
                    parser = ExportPreviewHTMLTextParser()
                    parser.feed(page_text)
                    blocks = parser.get_blocks()
                    if not blocks:
                        continue

                    title = blocks[0].strip()
                    if not title:
                        title = f"{chapter_fallback_title} {order_index + 1}"
                    body_blocks = blocks[1:] if len(blocks) > 1 else blocks
                    chapters.append(
                        ExportPreviewRawChapter(
                            title=title,
                            text_blocks=tuple(body_blocks),
                        )
                    )

                if chapters:
                    return tuple(chapters)
        except Exception:
            # 非法 EPUB 直接退化为单章，避免中断整个预览页面。
            pass

        return (
            ExportPreviewRawChapter(title=chapter_fallback_title, text_blocks=tuple()),
        )
