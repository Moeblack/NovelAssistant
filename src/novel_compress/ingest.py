import re
from pathlib import Path
from typing import Iterator, Tuple, Optional
from dataclasses import dataclass

@dataclass
class RawChapter:
    """表示从源文本中读取的原始章节。"""
    title: str
    content: str
    volume: str = "default"
    chapter_number: Optional[int] = None

class IngestionError(Exception):
    """摄取过程中的错误。"""
    pass

# 匹配标准中文章节标题的正则表达式
# 例如： "第1章", "第一百五十章", "第十章 具体的标题"
CHAPTER_HEADER_REGEX = re.compile(r"^\s*(第[零一二三四五六七八九十百千万亿两0-9〇○]+章)\s*(.*)$")
CHINESE_NUMERAL_MAP = {
    "零": 0, "〇": 0, "○": 0,
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9,
    "十": 10, "百": 100, "千": 1000, "万": 10000, "亿": 100000000
}
CHINESE_NUMERAL_EXTRA = {"廿": 20, "卅": 30, "卌": 40}
CHINESE_NUMERAL_CHAR_SET = set(CHINESE_NUMERAL_MAP.keys()) | set(CHINESE_NUMERAL_EXTRA.keys())
CHAPTER_NUMERAL_REGEX = re.compile(r"第\s*([零一二三四五六七八九十百千万亿两〇○廿卅卌0-9]+)\s*章")

def chinese_numeral_to_int(text: str) -> int:
    """将常见中文数字表达转换成整数，支持到亿。"""
    if not text:
        return 0

    # 直接映射特殊写法
    if text in CHINESE_NUMERAL_EXTRA:
        return CHINESE_NUMERAL_EXTRA[text]

    total = 0
    section = 0  # 小节数值 (到万/亿前)
    number = 0   # 当前累积的个位

    for char in text:
        if char in CHINESE_NUMERAL_EXTRA:
            number += CHINESE_NUMERAL_EXTRA[char]
            continue

        value = CHINESE_NUMERAL_MAP.get(char)
        if value is None:
            continue

        if value in (10, 100, 1000):
            if number == 0:
                number = 1
            section += number * value
            number = 0
        elif value in (10000, 100000000):
            section = (section + number) * value
            total += section
            section = 0
            number = 0
        else:
            number = value

    return total + section + number

def parse_chapter_number(number_str: str) -> int:
    """尝试将中文或阿拉伯数字的章节号解析为整数。
    这里是一个简化的实现，对于复杂的中文数字可能需要更完善的库。
    目前主要处理阿拉伯数字，对于纯中文数字可能需要额外依赖或更复杂的逻辑。
    为了 MVP，我们先假设如果不是阿拉伯数字，就返回 0 或自增 ID。
    """
    # 提取数字部分
    num_part = re.search(r"[0-9]+", number_str)
    if num_part:
        return int(num_part.group())

    match = CHAPTER_NUMERAL_REGEX.search(number_str)
    if match:
        return chinese_numeral_to_int(match.group(1))

    # 回退：仅保留可能的中文数字字符进行解析
    filtered = "".join(ch for ch in number_str if ch in CHINESE_NUMERAL_CHAR_SET)
    return chinese_numeral_to_int(filtered)

def ingest_source(source_path: Path, volume: str = "default") -> Iterator[RawChapter]:
    """从源路径摄取章节。源可以是单个文本文件或包含文本文件的目录。"""
    if not source_path.exists():
        raise IngestionError(f"路径不存在: {source_path}")

    if source_path.is_file():
        yield from _parse_single_file(source_path, volume)
    elif source_path.is_dir():
        # 获取目录下所有的 .txt 文件，并按文件名排序
        # 注意：简单的字母排序可能导致 chapter10.txt 排在 chapter2.txt 之前
        # 对于 MVP，我们暂时假设用户会合理命名文件（例如 01.txt, 02.txt）
        txt_files = sorted([f for f in source_path.glob("*.txt") if f.is_file()])
        
        if not txt_files:
             raise IngestionError(f"在目录中未找到 .txt 文件: {source_path}")

        for txt_file in txt_files:
            yield from _parse_single_file(txt_file, volume)
    else:
        raise IngestionError(f"不支持的输入类型: {source_path}")

def _parse_single_file(file_path: Path, volume: str = "default") -> Iterator[RawChapter]:
    """读取单个文本文件并将其分割为章节。"""
    current_title = ""
    current_lines = []
    chapter_count = 0

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.rstrip()
                match = CHAPTER_HEADER_REGEX.match(line)
                
                if match:
                    # 如果已经有累积的内容，先 yield 前一章
                    if current_title or current_lines:
                        # 对于文件开头的内容（前言等），可能没有匹配到章节标题
                        yield RawChapter(
                            title=current_title if current_title else "前言/序章",
                            content="\n".join(current_lines),
                            volume=volume,
                            chapter_number=parse_chapter_number(current_title) if current_title else 0
                        )
                    
                    # 开始新的一章
                    chapter_part = match.group(1)
                    title_part = match.group(2)
                    current_title = f"{chapter_part} {title_part}".strip()
                    current_lines = []
                    chapter_count += 1
                else:
                    current_lines.append(line)
            
            # yield 最后一章
            if current_title or current_lines:
                yield RawChapter(
                    title=current_title if current_title else "前言/序章",
                    content="\n".join(current_lines),
                    volume=volume,
                    chapter_number=parse_chapter_number(current_title) if current_title else 0
                )

    except UnicodeDecodeError:
        raise IngestionError(f"文件编码错误，请确保使用 UTF-8: {file_path}")
    except Exception as e:
        raise IngestionError(f"读取文件时出错: {e}")
