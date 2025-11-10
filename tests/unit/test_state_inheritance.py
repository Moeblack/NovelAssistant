from pathlib import Path
from click.testing import CliRunner
from unittest.mock import MagicMock, patch

from novel_compress.commands.process_retry import process as process_command
from novel_compress.ingest import RawChapter
from novel_compress.models import Secret, WorldState


class DummyLLMClient:
    """Minimal stub that returns deterministic JSON payloads for each stage."""

    def __init__(self):
        self._call_index = 0

    def generate_json(self, system_prompt: str, user_prompt: str):
        self._call_index += 1
        if self._call_index == 1:
            return {
                "core": {
                    "summary": "测试摘要",
                    "emotional_tone": "平稳",
                    "characters": [
                        {
                            "name": "路明非",
                            "psychological_reason": "关心伙伴",
                            "objective_reason": "获取线索"
                        }
                    ]
                }
            }
        if self._call_index == 2:
            return {
                "pacing": {
                    "red_bar_score": 2,
                    "red_bar_evidence": "剧情推进",
                    "blue_bar_score": 1,
                    "blue_bar_evidence": "情感升温"
                }
            }
        return {
            "updates": {
                "secrets": [
                    {
                        "id": "legacy",
                        "operation": "update",
                        "fact": "updated fact",
                        "known_by": ["路明非"],
                        "unknown_to": []
                    },
                    {
                        "id": "fresh",
                        "operation": "new",
                        "fact": "fresh fact",
                        "known_by": ["诺诺"],
                        "unknown_to": []
                    }
                ],
                "plot_threads": []
            }
        }


def test_process_inherits_state(tmp_path):
    runner = CliRunner()
    with runner.isolated_filesystem(temp_dir=tmp_path):
        input_dir = Path("input")
        input_dir.mkdir()
        novel_path = input_dir / "volume2.txt"
        novel_path.write_text("dummy content", encoding="utf-8")

        sample_chapter = RawChapter(
            title="第1章 测试",
            content="dummy content",
            volume="2",
            chapter_number=1
        )

        inherited_state = WorldState(
            volume_id="1",
            chapter_number=50,
            knowledge_base={
                "legacy": Secret(
                    fact="old fact",
                    known_by=[],
                    unknown_to=["路明非"]
                )
            },
            active_plot_threads=[]
        )

        with patch("novel_compress.commands.process_retry.ingest_source", return_value=[sample_chapter]) as mock_ingest, \
             patch("novel_compress.commands.process_retry.chunk_by_scene", return_value=["dummy content"]), \
             patch("novel_compress.commands.process_retry.get_llm_client", return_value=DummyLLMClient()), \
             patch("novel_compress.commands.process_retry.ChapterRepo") as MockChapterRepo, \
             patch("novel_compress.commands.process_retry.StateRepo") as MockStateRepo:

            chapter_repo = MagicMock()
            chapter_repo.get.return_value = None
            MockChapterRepo.return_value = chapter_repo

            state_repo = MagicMock()
            state_repo.get_latest.return_value = None
            state_repo.get_last_for_volume.return_value = inherited_state
            MockStateRepo.return_value = state_repo

            result = runner.invoke(
                process_command,
                [str(novel_path), "--volume", "2", "--inherit-from", "1", "--retries", "1"],
            )

            assert result.exit_code == 0, result.output
            mock_ingest.assert_called_once()
            state_repo.get_last_for_volume.assert_called_once_with("1")
            state_repo.save.assert_called_once()

            saved_state = state_repo.save.call_args[0][0]
            assert isinstance(saved_state, WorldState)
            assert saved_state.volume_id == "2"
            assert saved_state.chapter_number == 1
            assert "fresh" in saved_state.knowledge_base
            assert saved_state.knowledge_base["legacy"].fact == "updated fact"
