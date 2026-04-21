from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from model.Item import Item
from module.QualityRule.QualityRuleMerger import QualityRuleMerger
from module.QualityRule.QualityRuleStatistics import QualityRuleStatistics


@dataclass(frozen=True)
class ProjectPrefilterRequest:
    """预过滤请求快照。"""

    token: int
    seq: int
    lg_path: str
    reason: str
    source_language: str
    target_language: str
    mtool_optimizer_enable: bool


@dataclass(frozen=True)
class WorkbenchFileEntrySnapshot:
    """工作台文件行快照。"""

    rel_path: str
    item_count: int
    file_type: Item.FileType


@dataclass(frozen=True)
class WorkbenchSnapshot:
    """工作台整体快照。"""

    file_count: int
    total_items: int
    translated: int
    translated_in_past: int
    untranslated: int
    entries: tuple[WorkbenchFileEntrySnapshot, ...]


@dataclass(frozen=True)
class AnalysisGlossaryImportPreviewEntry:
    """分析候选导入预演中的单条快照。"""

    entry: dict[str, Any]
    statistics_key: str
    is_new: bool
    incoming_indexes: tuple[int, ...]


@dataclass(frozen=True)
class AnalysisGlossaryImportPreview:
    """分析候选导入预演结果。"""

    merged_entries: tuple[dict[str, Any], ...]
    report: QualityRuleMerger.Report
    entries: tuple[AnalysisGlossaryImportPreviewEntry, ...]
    statistics_results: dict[str, QualityRuleStatistics.RuleStatResult]
    subset_parents: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class ProjectFileMutationResult:
    """工程文件变更结果。"""

    rel_path: str
    old_rel_path: str | None = None
    matched: int = 0
    new: int = 0
    total: int = 0


class ExportPreviewMode(StrEnum):
    """导出预览页面的阅读模式。"""

    SOURCE = "SOURCE"
    TRANSLATED = "TRANSLATED"
    BILINGUAL = "BILINGUAL"


class ExportPreviewFileFormat(StrEnum):
    """导出预览支持的文件格式。"""

    NONE = "NONE"
    TXT = "TXT"
    MD = "MD"
    EPUB = "EPUB"


class ExportPreviewBackgroundStyle(StrEnum):
    """导出预览阅读区的背景风格。"""

    AUTO = "AUTO"
    PAPER = "PAPER"
    MIST = "MIST"


@dataclass(frozen=True)
class ExportPreviewReaderSettings:
    """导出预览阅读设置。"""

    font_size: int = 16
    line_spacing: int = 160
    background_style: ExportPreviewBackgroundStyle = ExportPreviewBackgroundStyle.AUTO


@dataclass(frozen=True)
class ExportPreviewState:
    """最近一次可读导出结果的稳定快照。"""

    latest_export_path: str = ""
    latest_bilingual_path: str = ""
    latest_export_time: str = ""


@dataclass(frozen=True)
class ExportPreviewRawChapter:
    """文件解析阶段产出的基础章节数据。"""

    title: str
    text_blocks: tuple[str, ...]


@dataclass(frozen=True)
class ExportPreviewChapterSnapshot:
    """页面渲染所需的章节快照。"""

    chapter_id: str
    title: str
    source_text_blocks: tuple[str, ...]
    translated_text_blocks: tuple[str, ...]
    order_index: int
    has_translation: bool


@dataclass(frozen=True)
class ExportPreviewSnapshot:
    """导出预览页面整体快照。"""

    source_format: ExportPreviewFileFormat
    current_mode: ExportPreviewMode
    has_translation: bool
    latest_export_path: str
    latest_export_time: str
    reader_settings: ExportPreviewReaderSettings
    chapters: tuple[ExportPreviewChapterSnapshot, ...]
