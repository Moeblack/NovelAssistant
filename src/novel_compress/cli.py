import click
from novel_compress.commands.init import init as init_command
from novel_compress.commands.process_retry import process as process_command
from novel_compress.commands.export import export as export_command
from novel_compress.commands.query import query as query_command
from novel_compress.commands.report import report as report_command
from novel_compress.commands.db import db as db_command
from novel_compress.commands.test import test_cmd

@click.group()
@click.version_option()
def main():
    """Novel Compressor CLI 工具。
    
    用于将小说章节压缩为结构化数据，以进行长期上下文跟踪。
    """
    pass

main.add_command(init_command, name="init")
main.add_command(process_command, name="process")
main.add_command(export_command, name="export")
main.add_command(query_command, name="query")
main.add_command(report_command, name="report")
main.add_command(test_cmd, name="test")
main.add_command(db_command, name="db")

if __name__ == "__main__":
    main()
