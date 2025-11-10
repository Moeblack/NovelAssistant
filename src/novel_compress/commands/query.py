import json
import click
from typing import List, Dict, Any

from novel_compress.repo.state import StateRepo
from novel_compress.models import WorldState, Secret, PlotThread

@click.group()
def query():
    """查询小说世界状态。"""
    pass

@query.command("state")
@click.option("--volume", default="1", help="卷 ID (默认为 '1')")
@click.option("--chapter", type=int, required=True, help="查看指定章节结束时的状态")
@click.option("--format", "output_format", type=click.Choice(["json", "markdown"]), default="json", help="输出格式（json 或 markdown）")
def query_state(volume: str, chapter: int, output_format: str):
    """查询特定章节的世界状态快照。"""
    repo = StateRepo()
    state = repo.get(volume, chapter)
    
    if not state:
        click.echo(f"未找到卷 '{volume}' 第 {chapter} 章的世界状态。", err=True)
        # 尝试查找最近的状态
        latest = repo.get_latest(volume, chapter + 1)
        if latest:
             click.echo(f"提示：最近的可用状态是在第 {latest.chapter_number} 章。", err=True)
        return

    if output_format == "json":
        click.echo(state.model_dump_json(indent=2, exclude_none=True))
    else:
        click.echo(_state_to_markdown(state))


def _state_to_markdown(state: WorldState) -> str:
    """Format world state as Markdown for easy sharing."""
    lines: List[str] = []
    lines.append(f"# 世界状态 · 卷 {state.volume_id} 第 {state.chapter_number} 章")
    lines.append("")

    lines.append("## 秘密 / 知识库")
    knowledge: Dict[str, Any] = state.knowledge_base or {}
    if knowledge:
        for secret_id in sorted(knowledge.keys()):
            secret = knowledge[secret_id]
            if isinstance(secret, Secret):
                fact = secret.fact
                known_by = secret.known_by
                unknown_to = secret.unknown_to
            else:
                fact = secret.get("fact", "")
                known_by = secret.get("known_by", [])
                unknown_to = secret.get("unknown_to", [])

            lines.append(f"- **[{secret_id}]** {fact}")
            if known_by:
                lines.append(f"  - 知道：{', '.join(known_by)}")
            if unknown_to:
                lines.append(f"  - 不知道：{', '.join(unknown_to)}")
    else:
        lines.append("- (暂无记录)")

    lines.append("")
    lines.append("## 活跃情节线")
    threads = state.active_plot_threads or []
    if threads:
        for thread in threads:
            if isinstance(thread, PlotThread):
                name = thread.name
                status = thread.status
                start = thread.start_chapter
                end = thread.end_chapter
            else:
                name = thread.get("name", "")
                status = thread.get("status", "")
                start = thread.get("start_chapter")
                end = thread.get("end_chapter")
            meta = f" | 起始: {start if start is not None else '-'} | 结束: {end if end is not None else '-'}"
            lines.append(f"- **{name}** | 状态: {status}{meta}")
    else:
        lines.append("- (暂无记录)")

    return "\n".join(lines)
