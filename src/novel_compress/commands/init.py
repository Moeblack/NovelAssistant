import os
import json
import click
from pathlib import Path

@click.command()
@click.argument("project_name")
def init(project_name: str):
    """初始化一个新的小说项目工作区。
    
    PROJECT_NAME: 项目名称（例如："DragonRaja"）
    """
    base_path = Path.cwd()
    
    # 定义需要创建的目录结构
    dirs_to_create = [
        base_path / "input",
        base_path / "output",
        base_path / ".novel-compress",
    ]
    
    click.echo(f"正在初始化项目 '{project_name}'...")
    
    for dir_path in dirs_to_create:
        if not dir_path.exists():
            dir_path.mkdir(parents=True)
            click.echo(f"  已创建目录: {dir_path.relative_to(base_path)}")
        else:
            click.echo(f"  目录已存在: {dir_path.relative_to(base_path)}")
            
    # 创建基本的配置文件
    config_path = base_path / ".novel-compress" / "config.json"
    if not config_path.exists():
        config_data = {
            "project_name": project_name,
            "version": "0.1.0",
            "settings": {
                "default_volume": "1"
            }
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        click.echo(f"  已创建配置文件: {config_path.relative_to(base_path)}")
    else:
        click.echo(f"  配置文件已存在: {config_path.relative_to(base_path)}")
        
    click.echo("\n项目初始化完成！")
    click.echo("将您的小说文本文件放入 'input/' 目录，然后运行 'novel-compress process' 开始处理。")