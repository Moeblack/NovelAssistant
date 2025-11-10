import csv
import json
import click
from pathlib import Path
from typing import List
from novel_compress.repo.chapter import ChapterRepo
from novel_compress.models import ChapterAnalysis

@click.group()
def export():
    """导出分析报告。"""
    pass

@export.command("chapter-outline")
@click.option("--volume", default="1", help="指定要导出的卷 ID (默认为 '1')")
@click.option("--output", "-o", type=click.Path(path_type=Path), help="输出文件路径 (默认输出到 output/ 目录)")
def chapter_outline(volume: str, output: Path):
    """导出标准格式的“一句话章纲”。"""
    repo = ChapterRepo()
    chapters = repo.list_by_volume(volume)
    
    if not chapters:
        click.echo(f"未找到卷 '{volume}' 的任何章节数据。", err=True)
        return

    if not output:
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        output = output_dir / f"chapter_outline_vol{volume}.txt"

    click.echo(f"正在导出 {len(chapters)} 章的章纲到 {output}...")

    with open(output, "w", encoding="utf-8") as f:
        for chapter in chapters:
            # 标准格式：第N章 标题：摘要
            # 摘要中可能包含换行符，最好替换为空格以保持“一句话”的风格
            clean_summary = chapter.core.summary.replace("\n", " ")
            line = f"第{chapter.chapter_number}章 {chapter.title}：{clean_summary}\n"
            f.write(line)

    click.echo("导出完成 ✓")

@export.command("pacing-chart")
@click.option("--volume", default="1", help="指定要导出的卷 ID (默认为 '1')")
@click.option("--format", type=click.Choice(['csv', 'json']), default="csv", help="输出格式 (默认 csv)")
@click.option("--output", "-o", type=click.Path(path_type=Path), help="输出文件路径 (默认输出到 output/ 目录)")
def pacing_chart(volume: str, format: str, output: Path):
    """导出节奏分析图表数据 (红条/蓝条)。"""
    repo = ChapterRepo()
    chapters = repo.list_by_volume(volume)
    
    if not chapters:
        click.echo(f"未找到卷 '{volume}' 的任何章节数据。", err=True)
        return

    # 确定输出路径
    if not output:
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        output = output_dir / f"pacing_chart_vol{volume}.{format}"

    click.echo(f"正在导出 {len(chapters)} 章的节奏数据到 {output}...")

    if format == "csv":
        _export_csv(chapters, output)
    else:
        _export_json(chapters, output)

    click.echo("导出完成 ✓")

def _export_csv(chapters: List[ChapterAnalysis], output_path: Path):
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Chapter", "Title", "Red Bar (Plot)", "Red Evidence", "Blue Bar (Emotion)", "Blue Evidence", "Emotional Tone"])
        for chapter in chapters:
            writer.writerow([
                chapter.chapter_number,
                chapter.title,
                chapter.pacing.red_bar_score,
                chapter.pacing.red_bar_evidence,
                chapter.pacing.blue_bar_score,
                chapter.pacing.blue_bar_evidence,
                (getattr(getattr(chapter, 'core', None), 'emotional_tone', '') or '')
            ])

def _export_json(chapters: List[ChapterAnalysis], output_path: Path):
    data = [
        {
            "chapter": c.chapter_number,
            "title": c.title,
            "pacing": c.pacing.model_dump()
        }
        for c in chapters
    ]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)



