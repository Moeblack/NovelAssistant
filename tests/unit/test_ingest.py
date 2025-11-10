import pytest

from novel_compress.ingest import parse_chapter_number


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("第1章 测试", 1),
        ("第12章 风起", 12),
        ("第一章 仙姝云韵", 1),
        ("第十章 ：", 10),
        ("第七十九章 乱世风云涌", 79),
        ("第七十七章 断情&殇", 77),
        ("第一百二十三章 长篇", 123),
        ("第〇章 序言", 0),
        ("序章", 0),
    ],
)
def test_parse_chapter_number_handles_chinese_numerals(title, expected):
    assert parse_chapter_number(title) == expected
