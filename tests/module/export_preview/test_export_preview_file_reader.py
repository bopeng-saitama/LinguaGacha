from __future__ import annotations

from module.ExportPreview.ExportPreviewFileReader import ExportPreviewFileReader


def test_read_txt_detects_chinese_and_japanese_chapter_titles() -> None:
    reader = ExportPreviewFileReader()

    chapters = reader.read_txt(
        "序章\n内容\n第1章 初见\n正文\n第2話 夜\n正文",
        chapter_fallback_title="正文",
    )

    assert [chapter.title for chapter in chapters] == [
        "序章",
        "第1章 初见",
        "第2話 夜",
    ]
    assert chapters[0].text_blocks == ("内容",)
    assert chapters[1].text_blocks == ("正文",)
    assert chapters[2].text_blocks == ("正文",)


def test_read_txt_falls_back_to_single_chapter_when_no_heading_matches() -> None:
    reader = ExportPreviewFileReader()

    chapters = reader.read_txt(
        "第一行\n第二行\n第三行",
        chapter_fallback_title="整本",
    )

    assert len(chapters) == 1
    assert chapters[0].title == "整本"
    assert chapters[0].text_blocks == ("第一行", "第二行", "第三行")
