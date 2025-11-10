import json
from pathlib import Path

import click

from novel_compress.db import DBClient
from novel_compress.db_schema import (
    ensure_collections,
    chapters_schema,
    world_states_schema,
)


@click.group()
def db():
    """数据库相关命令（初始化/导出 Schema）。"""
    pass


@db.command("init")
def db_init():
    """创建/更新集合的 Schema 验证器与索引（幂等）。"""
    db = DBClient.get_db()
    ensure_collections(db)
    click.echo("MongoDB 集合与索引已就绪（已应用 JSON Schema 验证器）。")


@db.command("export-schema")
@click.option("--out-dir", type=click.Path(path_type=Path), default=Path("output/schemas"))
def export_schema(out_dir: Path):
    """导出 JSON Schema（用于文档或外部工具）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    chapters = chapters_schema()
    world_states = world_states_schema()

    (out_dir / "chapters.schema.json").write_text(
        json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "world_states.schema.json").write_text(
        json.dumps(world_states, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    click.echo(f"已导出 Schema 至: {out_dir}")

