import os
from pathlib import Path
from click.testing import CliRunner
from novel_compress.commands.init import init
from novel_compress.db import DBClient, DEFAULT_MONGO_URI, DEFAULT_DB_NAME
from unittest.mock import patch, MagicMock

def test_init_command(tmp_path):
    """测试 init 命令是否正确创建了目录结构和配置文件。"""
    runner = CliRunner()
    
    # 在临时目录中运行测试
    with runner.isolated_filesystem(temp_dir=tmp_path):
        result = runner.invoke(init, ["TestProject"])
        
        assert result.exit_code == 0
        assert "正在初始化项目 'TestProject'..." in result.output
        assert "项目初始化完成！" in result.output
        
        # 验证目录是否已创建
        assert Path("input").exists()
        assert Path("input").is_dir()
        assert Path("output").exists()
        assert Path("output").is_dir()
        assert Path(".novel-compress").exists()
        assert Path(".novel-compress").is_dir()
        
        # 验证配置文件是否已创建且内容正确
        config_path = Path(".novel-compress/config.json")
        assert config_path.exists()
        assert config_path.is_file()
        
        import json
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
            assert config["project_name"] == "TestProject"
            assert config["version"] == "0.1.0"

def test_init_command_idempotency(tmp_path):
    """测试 init 命令的幂等性（重复运行不会报错）。"""
    runner = CliRunner()
    with runner.isolated_filesystem(temp_dir=tmp_path):
        # 第一次运行
        result1 = runner.invoke(init, ["TestProject"])
        assert result1.exit_code == 0
        
        # 第二次运行
        result2 = runner.invoke(init, ["TestProject"])
        assert result2.exit_code == 0
        assert "目录已存在" in result2.output
        assert "配置文件已存在" in result2.output

@patch("novel_compress.db.MongoClient")
def test_db_client_singleton(mock_mongo_client):
    """测试 DBClient 是否正确实现了单例模式。"""
    # 重置单例
    DBClient._instance = None
    
    client1 = DBClient.get_client()
    client2 = DBClient.get_client()
    
    assert client1 is client2
    mock_mongo_client.assert_called_once_with(DEFAULT_MONGO_URI)

@patch("novel_compress.db.MongoClient")
def test_db_client_env_var(mock_mongo_client):
    """测试 DBClient 是否尊重环境变量。"""
    # 重置单例
    DBClient._instance = None
    
    test_uri = "mongodb://test-server:27017/"
    with patch.dict(os.environ, {"MONGO_URI": test_uri}):
        DBClient.get_client()
        mock_mongo_client.assert_called_once_with(test_uri)

@patch("novel_compress.db.MongoClient")
def test_get_db(mock_mongo_client):
    """测试 get_db 是否返回正确的数据库对象。"""
    DBClient._instance = None
    mock_client_instance = MagicMock()
    mock_mongo_client.return_value = mock_client_instance
    
    # 测试默认数据库名称
    DBClient.get_db()
    mock_client_instance.__getitem__.assert_called_with(DEFAULT_DB_NAME)
    
    # 测试自定义数据库名称
    DBClient.get_db("custom_db")
    mock_client_instance.__getitem__.assert_called_with("custom_db")