import click
import pytest
from pathlib import Path

@click.command("test")
@click.option("--unit", is_flag=True, help="仅运行快速单元测试 (L1)")
@click.option("--smoke", is_flag=True, help="仅运行集成冒烟测试 (L2)")
@click.option("--regression", is_flag=True, help="运行完整的回归测试 (L3)")
def test_cmd(unit: bool, smoke: bool, regression: bool):
    """运行自动化测试套件。"""
    args = []
    
    if unit:
        args.append("tests/unit")
    if smoke:
        args.append("tests/integration")
    if regression:
        args.append("tests/regression")
        
    # 如果没有指定任何标志，默认运行 unit 和 smoke
    if not any([unit, smoke, regression]):
        args.append("tests/unit")
        args.append("tests/integration")
        
    click.echo(f"正在运行测试: {' '.join(args)} ...")
    # pytest.main 需要一个列表作为参数
    exit_code = pytest.main(args)
    
    if exit_code == 0:
        click.echo("测试通过！")
    else:
        # pytest.main 返回的退出码可能不是标准的 0/1
        click.echo("测试失败。", err=True)
        # 我们不在这里 sys.exit，让 click 处理