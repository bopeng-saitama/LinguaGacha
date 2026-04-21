from __future__ import annotations

from pathlib import Path

from module.Config import Config
from module.Data.Core.DataTypes import ExportPreviewBackgroundStyle
from module.Data.Core.DataTypes import ExportPreviewReaderSettings
from module.Data.Project.ExportPreviewService import ExportPreviewService


def test_build_empty_preview_snapshot_returns_source_only_state(fs) -> None:
    del fs

    service = ExportPreviewService()
    snapshot = service.build_snapshot(
        lg_path="/workspace/project.lg",
        assets={"story.txt": "序章\n第一行\n第二行".encode("utf-8")},
        extras={},
        config=Config(),
    )

    assert snapshot.current_mode == "SOURCE"
    assert snapshot.has_translation is False
    assert snapshot.latest_export_path == ""
    assert len(snapshot.chapters) == 1
    assert snapshot.chapters[0].title == "序章"
    assert snapshot.chapters[0].source_text_blocks == ("第一行", "第二行")


def test_build_snapshot_reads_latest_exported_translation(fs) -> None:
    del fs

    export_root = Path("/workspace/project_Translated")
    export_root.mkdir(parents=True, exist_ok=True)
    (export_root / "story.zh.txt").write_text(
        "序章\n译第一行\n译第二行",
        encoding="utf-8",
    )

    service = ExportPreviewService()
    snapshot = service.build_snapshot(
        lg_path="/workspace/project.lg",
        assets={"story.txt": "序章\n第一行\n第二行".encode("utf-8")},
        extras={
            "export_preview": {
                "latest_export_path": str(export_root),
                "latest_export_time": "2026-04-20 12:00:00",
            }
        },
        config=Config(),
    )

    assert snapshot.current_mode == "TRANSLATED"
    assert snapshot.has_translation is True
    assert snapshot.latest_export_path.endswith("project_Translated")
    assert snapshot.latest_export_time == "2026-04-20 12:00:00"
    assert snapshot.chapters[0].translated_text_blocks == ("译第一行", "译第二行")


def test_build_snapshot_prefers_latest_discovered_export_root(fs) -> None:
    del fs

    stale_root = Path("/workspace/project_Translated")
    stale_root.mkdir(parents=True, exist_ok=True)
    (stale_root / "story.zh.txt").write_text(
        "序章\n旧译文",
        encoding="utf-8",
    )

    latest_root = Path("/workspace/project_Translated_20260421_101500")
    latest_root.mkdir(parents=True, exist_ok=True)
    (latest_root / "story.zh.txt").write_text(
        "序章\n新译文",
        encoding="utf-8",
    )

    service = ExportPreviewService()
    snapshot = service.build_snapshot(
        lg_path="/workspace/project.lg",
        assets={"story.txt": "序章\n原文".encode("utf-8")},
        extras={
            "export_preview": {
                "latest_export_path": str(stale_root),
                "latest_export_time": "2026-04-20 12:00:00",
            }
        },
        config=Config(),
    )

    assert snapshot.latest_export_path == str(latest_root)
    assert snapshot.chapters[0].translated_text_blocks == ("新译文",)


def test_build_snapshot_ignores_bilingual_export_root_when_discovering_latest(
    fs,
) -> None:
    del fs

    translated_root = Path("/workspace/test.txt_译文_20260421_000929")
    translated_root.mkdir(parents=True, exist_ok=True)
    (translated_root / "test.zh.txt").write_text(
        "序章\n最新单语译文",
        encoding="utf-8",
    )

    bilingual_root = Path("/workspace/test.txt_译文_双语对照_20260421_000929")
    bilingual_root.mkdir(parents=True, exist_ok=True)
    (bilingual_root / "test.ja.zh.txt").write_text(
        "序章\n原文\n译文",
        encoding="utf-8",
    )

    service = ExportPreviewService()
    snapshot = service.build_snapshot(
        lg_path="/workspace/test.txt.lg",
        assets={"test.txt": "序章\n原文".encode("utf-8")},
        extras={},
        config=Config(),
    )

    assert snapshot.latest_export_path == str(translated_root)
    assert snapshot.has_translation is True
    assert snapshot.chapters[0].translated_text_blocks == ("最新单语译文",)


def test_build_snapshot_uses_project_target_language_over_current_config(fs) -> None:
    del fs

    export_root = Path("/workspace/project_Translated")
    export_root.mkdir(parents=True, exist_ok=True)
    (export_root / "story.zh.txt").write_text(
        "序章\n旧工程译文",
        encoding="utf-8",
    )

    service = ExportPreviewService()
    snapshot = service.build_snapshot(
        lg_path="/workspace/project.lg",
        assets={"story.txt": "序章\n原文".encode("utf-8")},
        extras={},
        config=Config(target_language="EN"),
        project_target_language="ZH",
    )

    assert snapshot.has_translation is True
    assert snapshot.chapters[0].translated_text_blocks == ("旧工程译文",)


def test_build_snapshot_falls_back_to_detect_translated_filename(fs) -> None:
    del fs

    export_root = Path("/workspace/project_Translated")
    export_root.mkdir(parents=True, exist_ok=True)
    (export_root / "story.zh.txt").write_text(
        "序章\n自动识别译文",
        encoding="utf-8",
    )

    service = ExportPreviewService()
    snapshot = service.build_snapshot(
        lg_path="/workspace/project.lg",
        assets={"story.txt": "序章\n原文".encode("utf-8")},
        extras={
            "export_preview": {
                "latest_export_path": str(export_root),
            }
        },
        config=Config(target_language="EN"),
    )

    assert snapshot.has_translation is True
    assert snapshot.chapters[0].translated_text_blocks == ("自动识别译文",)


def test_set_state_preserves_reader_settings() -> None:
    service = ExportPreviewService()

    extras = service.set_state(
        {
            "export_preview": {
                "reader_settings": {
                    "font_size": 20,
                    "line_spacing": 180,
                    "background_style": "PAPER",
                }
            }
        },
        state=service.get_state(
            {
                "export_preview": {
                    "latest_export_path": "/tmp/out",
                    "latest_export_time": "2026-04-21 10:00:00",
                }
            }
        ),
    )

    assert extras["export_preview"]["reader_settings"]["font_size"] == 20


def test_set_reader_settings_preserves_export_state() -> None:
    service = ExportPreviewService()

    extras = service.set_reader_settings(
        {
            "export_preview": {
                "latest_export_path": "/tmp/out",
                "latest_export_time": "2026-04-21 10:00:00",
            }
        },
        ExportPreviewReaderSettings(
            font_size=20,
            line_spacing=180,
            background_style=ExportPreviewBackgroundStyle.PAPER,
        ),
    )

    assert extras["export_preview"]["latest_export_path"] == "/tmp/out"
    assert extras["export_preview"]["reader_settings"]["background_style"] == "PAPER"
