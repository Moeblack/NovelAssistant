import json
import pytest
from pathlib import Path
from click.testing import CliRunner
from unittest.mock import patch, MagicMock
import mongomock

from novel_compress.commands.process import process
from novel_compress.db import DBClient

@pytest.fixture
def mock_mongo():
    """使用 mongomock 替换真实的 MongoDB 客户端。"""
    with patch("novel_compress.db.MongoClient", side_effect=mongomock.MongoClient):
        # 重置单例以确保使用 mock 客户端
        DBClient._instance = None
        yield
        DBClient._instance = None

@pytest.fixture
def mock_llm():
    """模拟 LLM 客户端返回固定的 JSON 响应。"""
    # 我们需要 mock novel_compress.llm.OpenAI，因为 LLMClient 在 __init__ 中实例化它
    with patch("novel_compress.llm.OpenAI") as mock_openai:
        mock_client_instance = MagicMock()
        mock_openai.return_value = mock_client_instance
        
        # 模拟聊天完成的响应结构
        # 我们需要模拟两次调用：一次核心分析，一次节奏分析
        
        # 1. 核心分析响应
        mock_core_resp = MagicMock()
        mock_core_resp.choices[0].message.content = json.dumps({
            "core": {
                "summary": "测试章节的摘要。",
                "emotional_tone": "平淡",
                "characters": [
                    {
                        "name": "测试角色",
                        "psychological_reason": "想要测试",
                        "objective_reason": "有测试环境"
                    }
                ]
            }
        })

        # 2. 节奏分析响应
        mock_pacing_resp = MagicMock()
        mock_pacing_resp.choices[0].message.content = json.dumps({
            "pacing": {
                "red_bar_score": 1,
                "red_bar_evidence": "测试进度+1",
                "blue_bar_score": 0,
                "blue_bar_evidence": ""
            }
        })

        # 3. 状态更新响应
        mock_state_resp = MagicMock()
        mock_state_resp.choices[0].message.content = json.dumps({
            "updates": {
                "secrets": [
                    {
                        "id": "secret_test",
                        "fact": "这是一个测试秘密",
                        "operation": "new",
                        "known_by": ["测试角色"],
                        "unknown_to": []
                    }
                ],
                "plot_threads": []
            }
        })
        
        # 使用 side_effect 按顺序返回不同的响应
        mock_client_instance.chat.completions.create.side_effect = [
            mock_core_resp,
            mock_pacing_resp,
            mock_state_resp
        ]
        
        yield mock_client_instance

def test_process_command_smoke(tmp_path, mock_mongo, mock_llm):
    """L2 冒烟测试：验证从文件读取到数据库存储的完整流程（模拟外部服务）。"""
    
    # 1. 准备测试数据
    chapter_content = "第1章 测试开始\n这是测试章节的正文内容。\n它应该被正确读取和分析。"
    input_file = tmp_path / "test_chapter.txt"
    input_file.write_text(chapter_content, encoding="utf-8")
    
    # 2. 运行 process 命令
    runner = CliRunner()
    # 注意：我们需要确保在测试期间重置 LLMClient 单例，否则它可能会持有一个旧的（非 mock 的）OpenAI 客户端
    with patch("novel_compress.llm._llm_client", None):
        result = runner.invoke(process, [str(input_file), "--volume", "test_vol"])
    
    # 3. 验证命令执行成功
    # 如果失败，打印输出以便调试
    if result.exit_code != 0:
        print(result.output)
        print(result.exception)

    assert result.exit_code == 0
    assert "开始处理文件" in result.output
    # 实际输出会包含完整的标题行，例如 "第 1 章 - 第1章 测试开始"
    assert "正在处理: [test_vol] 第 1 章 - 第1章 测试开始" in result.output
    assert "完成" in result.output
    
    # 4. 验证数据是否存入 (Mock) 数据库
    db = DBClient.get_db()
    collection = db["chapters"]
    saved_doc = collection.find_one({"volume_id": "test_vol", "chapter_number": 1})
    
    assert saved_doc is not None
    assert saved_doc["title"] == "第1章 测试开始"
    assert saved_doc["core"]["summary"] == "测试章节的摘要。"
    # 验证节奏数据也已保存
    assert saved_doc["pacing"]["red_bar_score"] == 1
    assert saved_doc["pacing"]["red_bar_evidence"] == "测试进度+1"

    # 5. 验证世界状态是否已保存
    state_collection = db["world_states"]
    saved_state = state_collection.find_one({"volume_id": "test_vol", "chapter_number": 1})
    
    assert saved_state is not None
    assert "secret_test" in saved_state["knowledge_base"]
    assert saved_state["knowledge_base"]["secret_test"]["fact"] == "这是一个测试秘密"