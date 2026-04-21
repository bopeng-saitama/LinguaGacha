from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from module.Config import Config
from module.Data.Core.DataTypes import ExportPreviewBackgroundStyle
from module.Data.Core.DataTypes import ExportPreviewChapterSnapshot
from module.Data.Core.DataTypes import ExportPreviewFileFormat
from module.Data.Core.DataTypes import ExportPreviewMode
from module.Data.Core.DataTypes import ExportPreviewRawChapter
from module.Data.Core.DataTypes import ExportPreviewReaderSettings
from module.Data.Core.DataTypes import ExportPreviewSnapshot
from module.Data.Core.DataTypes import ExportPreviewState
from module.ExportPreview.ExportPreviewFileReader import ExportPreviewFileReader
from module.Localizer.LocalizerEN import LocalizerEN
from module.Localizer.LocalizerZH import LocalizerZH


class ExportPreviewService:
    """导出预览数据服务。

    这个服务负责把工程资产、最近一次导出结果和阅读设置收口成稳定快照。
    """

    PREVIEW_META_KEY = "export_preview"
    READER_SETTINGS_KEY = "reader_settings"
    DEFAULT_READER_SETTINGS = ExportPreviewReaderSettings()
    TRANSLATED_SUFFIXES = (
        LocalizerZH.path_translated,
        LocalizerEN.path_translated,
    )
    BILINGUAL_SUFFIXES = (
        LocalizerZH.path_translated_bilingual,
        LocalizerEN.path_translated_bilingual,
    )

    def __init__(
        self,
        file_reader: ExportPreviewFileReader | None = None,
    ) -> None:
        self.file_reader = file_reader or ExportPreviewFileReader()

    def get_preview_dict(self, extras: dict[str, Any]) -> dict[str, Any]:
        """统一读取 export_preview 子字典，避免外层散落类型分支。"""

        preview = extras.get(self.PREVIEW_META_KEY, {})
        if not isinstance(preview, dict):
            return {}
        return dict(preview)

    def get_state(self, extras: dict[str, Any]) -> ExportPreviewState:
        """从 translation_extras 中提取最近一次导出预览状态。"""

        preview = self.get_preview_dict(extras)
        latest_export_path = preview.get("latest_export_path", "")
        latest_bilingual_path = preview.get("latest_bilingual_path", "")
        latest_export_time = preview.get("latest_export_time", "")
        return ExportPreviewState(
            latest_export_path=latest_export_path
            if isinstance(latest_export_path, str)
            else "",
            latest_bilingual_path=latest_bilingual_path
            if isinstance(latest_bilingual_path, str)
            else "",
            latest_export_time=latest_export_time
            if isinstance(latest_export_time, str)
            else "",
        )

    def get_reader_settings(
        self,
        extras: dict[str, Any],
    ) -> ExportPreviewReaderSettings:
        """从 translation_extras 中提取导出预览阅读设置。"""

        preview = self.get_preview_dict(extras)
        raw_settings = preview.get(self.READER_SETTINGS_KEY, {})
        if not isinstance(raw_settings, dict):
            return self.DEFAULT_READER_SETTINGS

        font_size = raw_settings.get(
            "font_size",
            self.DEFAULT_READER_SETTINGS.font_size,
        )
        line_spacing = raw_settings.get(
            "line_spacing",
            self.DEFAULT_READER_SETTINGS.line_spacing,
        )
        background_style = raw_settings.get(
            "background_style",
            self.DEFAULT_READER_SETTINGS.background_style.value,
        )

        if not isinstance(font_size, int):
            font_size = self.DEFAULT_READER_SETTINGS.font_size
        if not isinstance(line_spacing, int):
            line_spacing = self.DEFAULT_READER_SETTINGS.line_spacing
        if not isinstance(background_style, str):
            background_style = self.DEFAULT_READER_SETTINGS.background_style.value

        try:
            background_enum = ExportPreviewBackgroundStyle(background_style)
        except ValueError:
            background_enum = self.DEFAULT_READER_SETTINGS.background_style

        return ExportPreviewReaderSettings(
            font_size=font_size,
            line_spacing=line_spacing,
            background_style=background_enum,
        )

    def set_state(
        self,
        extras: dict[str, Any],
        state: ExportPreviewState,
    ) -> dict[str, Any]:
        """回写最近一次导出预览状态。"""

        next_extras = dict(extras)
        preview = self.get_preview_dict(extras)
        preview.update(
            {
                "latest_export_path": state.latest_export_path,
                "latest_bilingual_path": state.latest_bilingual_path,
                "latest_export_time": state.latest_export_time,
            }
        )
        next_extras[self.PREVIEW_META_KEY] = preview
        return next_extras

    def set_reader_settings(
        self,
        extras: dict[str, Any],
        settings: ExportPreviewReaderSettings,
    ) -> dict[str, Any]:
        """回写阅读设置，同时保留导出状态。"""

        next_extras = dict(extras)
        preview = self.get_preview_dict(extras)
        preview[self.READER_SETTINGS_KEY] = {
            "font_size": settings.font_size,
            "line_spacing": settings.line_spacing,
            "background_style": settings.background_style.value,
        }
        next_extras[self.PREVIEW_META_KEY] = preview
        return next_extras

    def build_snapshot(
        self,
        *,
        lg_path: str,
        assets: dict[str, bytes],
        extras: dict[str, Any],
        config: Config,
        project_target_language: str | None = None,
    ) -> ExportPreviewSnapshot:
        """构造页面渲染所需的统一快照。"""

        state = self.get_state(extras)
        reader_settings = self.get_reader_settings(extras)
        target_language = self.resolve_target_language(
            config=config,
            project_target_language=project_target_language,
        )
        latest_export_path, latest_export_time = self.resolve_latest_export_info(
            lg_path=lg_path,
            state=state,
        )
        chapters = self.build_chapter_snapshots(
            assets=assets,
            latest_export_path=latest_export_path,
            target_language=target_language,
        )
        has_translation = any(chapter.has_translation for chapter in chapters)
        source_format = self.resolve_source_format(assets)
        current_mode = (
            ExportPreviewMode.TRANSLATED
            if has_translation
            else ExportPreviewMode.SOURCE
        )
        return ExportPreviewSnapshot(
            source_format=source_format,
            current_mode=current_mode,
            has_translation=has_translation,
            latest_export_path=latest_export_path,
            latest_export_time=latest_export_time,
            reader_settings=reader_settings,
            chapters=chapters,
        )

    def resolve_latest_export_info(
        self,
        *,
        lg_path: str,
        state: ExportPreviewState,
    ) -> tuple[str, str]:
        """优先使用工程目录中最新的真实导出目录。"""

        current_path = state.latest_export_path
        if not Path(current_path).exists():
            current_path = ""

        discovered_paths = self.discover_translated_export_paths(lg_path)
        latest_discovered_path = discovered_paths[0] if discovered_paths else ""
        resolved_path = latest_discovered_path or current_path
        if not resolved_path:
            return "", ""

        if resolved_path == state.latest_export_path and state.latest_export_time:
            return resolved_path, state.latest_export_time

        try:
            modified_time = Path(resolved_path).stat().st_mtime
        except OSError:
            return "", ""

        return resolved_path, datetime.fromtimestamp(modified_time).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    def discover_translated_export_paths(self, lg_path: str) -> tuple[str, ...]:
        """扫描当前工程目录并按修改时间倒序返回译文导出目录。"""

        project_path = Path(lg_path)
        project_dir = project_path.parent
        project_stem = project_path.stem
        if not project_stem or not project_dir.exists():
            return tuple()

        prefixes = tuple(
            f"{project_stem}_{suffix}" for suffix in self.TRANSLATED_SUFFIXES
        )
        bilingual_prefixes = tuple(
            f"{project_stem}_{suffix}" for suffix in self.BILINGUAL_SUFFIXES
        )
        matched_paths: list[Path] = []
        for child in project_dir.iterdir():
            if not child.is_dir():
                continue
            # 双语目录名称以前缀形式包含“译文”，这里必须先排除，
            # 否则刷新时会把“译文_双语对照”误判成最新的单语导出目录。
            if any(child.name.startswith(prefix) for prefix in bilingual_prefixes):
                continue
            if any(child.name.startswith(prefix) for prefix in prefixes):
                matched_paths.append(child)

        matched_paths.sort(
            key=self.get_path_mtime,
            reverse=True,
        )
        return tuple(str(path) for path in matched_paths)

    def build_actual_bilingual_path(
        self,
        *,
        lg_path: str,
        translated_path: str,
    ) -> str:
        """根据真实译文目录推导对应的双语目录。"""

        translated_dir = Path(translated_path)
        project_stem = Path(lg_path).stem
        if not project_stem or not translated_dir.name:
            return ""

        for translated_suffix, bilingual_suffix in zip(
            self.TRANSLATED_SUFFIXES,
            self.BILINGUAL_SUFFIXES,
            strict=True,
        ):
            translated_base = f"{project_stem}_{translated_suffix}"
            if not translated_dir.name.startswith(translated_base):
                continue

            suffix = translated_dir.name[len(translated_base) :]
            bilingual_path = translated_dir.with_name(
                f"{project_stem}_{bilingual_suffix}{suffix}"
            )
            return str(bilingual_path)

        return ""

    def get_path_mtime(self, path: Path) -> float:
        """统一读取路径修改时间，避免排序时散落异常处理。"""

        try:
            return path.stat().st_mtime
        except OSError:
            return 0.0

    def build_chapter_snapshots(
        self,
        *,
        assets: dict[str, bytes],
        latest_export_path: str,
        target_language: str,
    ) -> tuple[ExportPreviewChapterSnapshot, ...]:
        """把原文资产与导出译文对齐为章节快照。"""

        snapshots: list[ExportPreviewChapterSnapshot] = []
        translated_root = Path(latest_export_path) if latest_export_path else None

        for rel_path in sorted(assets):
            raw_source_chapters = self.file_reader.read_from_bytes(
                rel_path=rel_path,
                content=assets[rel_path],
            )
            raw_translated_chapters = self.read_translated_chapters(
                translated_root=translated_root,
                rel_path=rel_path,
                target_language=target_language,
            )

            for chapter_index, source_chapter in enumerate(raw_source_chapters):
                translated_blocks = tuple()
                if chapter_index < len(raw_translated_chapters):
                    translated_blocks = raw_translated_chapters[
                        chapter_index
                    ].text_blocks

                snapshots.append(
                    ExportPreviewChapterSnapshot(
                        chapter_id=f"{rel_path}:{chapter_index}",
                        title=source_chapter.title,
                        source_text_blocks=source_chapter.text_blocks,
                        translated_text_blocks=translated_blocks,
                        order_index=len(snapshots),
                        has_translation=bool(translated_blocks),
                    )
                )

        return tuple(snapshots)

    def read_translated_chapters(
        self,
        *,
        translated_root: Path | None,
        rel_path: str,
        target_language: str,
    ) -> tuple[ExportPreviewRawChapter, ...]:
        """从最近一次导出目录读取对应译文。"""

        if translated_root is None or not translated_root.exists():
            return tuple()

        translated_file = self.resolve_translated_file_path(
            translated_root=translated_root,
            rel_path=rel_path,
            target_language=target_language,
        )
        if not translated_file.exists() or not translated_file.is_file():
            return tuple()

        return self.file_reader.read_from_bytes(
            rel_path=translated_file.name,
            content=translated_file.read_bytes(),
            chapter_fallback_title=self.file_reader.build_fallback_title(rel_path),
        )

    def build_translated_rel_path(self, rel_path: str, target_language: str) -> str:
        """根据项目目标语言复用既有导出文件命名规则。"""

        path = Path(rel_path)
        return str(
            path.with_name(f"{path.stem}.{target_language.lower()}{path.suffix}")
        )

    def resolve_target_language(
        self,
        *,
        config: Config,
        project_target_language: str | None,
    ) -> str:
        """优先使用工程元数据中的目标语言，避免旧工程受全局设置漂移影响。"""

        if isinstance(project_target_language, str) and project_target_language.strip():
            return project_target_language.strip()
        return str(config.target_language)

    def resolve_translated_file_path(
        self,
        *,
        translated_root: Path,
        rel_path: str,
        target_language: str,
    ) -> Path:
        """优先按预期语言定位译文文件，失败时回退到目录内自动识别。"""

        expected_file = translated_root / self.build_translated_rel_path(
            rel_path,
            target_language,
        )
        if expected_file.exists() and expected_file.is_file():
            return expected_file

        rel_file = Path(rel_path)
        parent_dir = translated_root / rel_file.parent
        if not parent_dir.exists() or not parent_dir.is_dir():
            return expected_file

        pattern = f"{rel_file.stem}.*{rel_file.suffix}"
        matched_files = [
            path
            for path in parent_dir.glob(pattern)
            if path.is_file() and path.name != rel_file.name
        ]
        if not matched_files:
            return expected_file

        matched_files.sort(key=self.get_path_mtime, reverse=True)
        return matched_files[0]

    def resolve_source_format(
        self,
        assets: dict[str, bytes],
    ) -> ExportPreviewFileFormat:
        """从工程资产中提取当前预览主格式。"""

        for rel_path in sorted(assets):
            file_format = self.file_reader.get_file_format(rel_path)
            if file_format != ExportPreviewFileFormat.NONE:
                return file_format
        return ExportPreviewFileFormat.NONE
