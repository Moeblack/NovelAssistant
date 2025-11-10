import click
from pathlib import Path
from tqdm import tqdm
from novel_compress.ingest import ingest_source, IngestionError
from novel_compress.chunker import chunk_by_scene
from novel_compress.llm import get_llm_client
from novel_compress.repo.chapter import ChapterRepo
from novel_compress.models import ChapterAnalysis, CoreAnalysis, PacingMetrics, WorldState, StateUpdate
from novel_compress.repo.state import StateRepo


def load_prompt(prompt_name: str) -> str:
    """从 prompts 目录加载对应的提示模板。"""
    current_dir = Path(__file__).parent
    prompt_path = current_dir.parent / "prompts" / f"{prompt_name}.txt"
    with open(prompt_path, "r", encoding="utf-8") as f:
        return f.read()


@click.command()
@click.argument("input_path", type=click.Path(exists=True, path_type=Path))
@click.option("--volume", default="1", help="指定本批处理的卷 ID (默认为 '1')")
@click.option("--force", is_flag=True, help="强制重新生成，忽略已存在的章节")
@click.option(
    "--inherit-from",
    "inherit_volume",
    help="缺少前置状态时，从指定卷继承世界状态（例如 '1'）。"
)
def process(input_path: Path, volume: str, force: bool, inherit_volume: str | None):
    """对小说文本进行分析处理。

    INPUT_PATH: 输入的 .txt 文件路径或包含若干 txt 的目录。
    """
    llm_client = get_llm_client()
    chapter_repo = ChapterRepo()
    state_repo = StateRepo()

    try:
        core_prompt_template = load_prompt("core")
        pacing_prompt_template = load_prompt("pacing")
        state_prompt_template = load_prompt("state")
    except FileNotFoundError as e:
        click.echo(f"提示模板缺失: {e}", err=True)
        return

    click.echo(f"开始处理文件: {input_path}, 卷: {volume}")

    try:
        total_chapters = None
        if input_path.is_dir():
            total_chapters = len(list(input_path.glob("*.txt")))

        chapters = ingest_source(input_path, volume=volume)

        for raw_chapter in tqdm(chapters, total=total_chapters, desc="章节处理", unit="章"):
            tqdm.write(f"正在处理: [{volume}] 第 {raw_chapter.chapter_number} 章 - {raw_chapter.title}...")

            if not force and raw_chapter.chapter_number is not None:
                existing = chapter_repo.get(volume, raw_chapter.chapter_number)
                if existing:
                    tqdm.write("  -> 跳过 (已存在)，可使用 --force 强制重算")
                    continue

            current_chapter_num = raw_chapter.chapter_number if raw_chapter.chapter_number is not None else 0
            previous_state = state_repo.get_latest(volume, current_chapter_num)
            inherited_state_used = False
            if not previous_state and inherit_volume:
                inherited_state = state_repo.get_last_for_volume(inherit_volume)
                if inherited_state:
                    previous_state = inherited_state.model_copy(deep=True)
                    previous_state.volume_id = volume
                    inherited_state_used = True

            if not previous_state:
                previous_state = WorldState(volume_id=volume, chapter_number=0)
            elif inherited_state_used:
                previous_state.chapter_number = 0
                tqdm.write(f"  -> 已继承卷 {inherit_volume} 的末状态作为起点")

            try:
                scenes = chunk_by_scene(raw_chapter.content)
                core_call_count = len(scenes) if len(scenes) > 1 else 1
                chapter_total_steps = core_call_count + 2
                chapter_id_display = raw_chapter.chapter_number if raw_chapter.chapter_number is not None else "?"
                chapter_progress_desc = f"章内进度 {chapter_id_display}"

                with tqdm(
                    total=chapter_total_steps,
                    leave=False,
                    position=1,
                    desc=chapter_progress_desc,
                    unit="req"
                ) as chapter_bar:
                    if len(scenes) > 1:
                        tqdm.write(f"  [检测到长章节，已分割为 {len(scenes)} 个场景] -> 分析核心...", end="")
                        scene_analyses = []
                        for i, scene_text in enumerate(scenes):
                            scene_prompt = core_prompt_template.replace(
                                "{{ title }}",
                                f"{raw_chapter.title} (场景 {i + 1}/{len(scenes)})"
                            ).replace("{{ content }}", scene_text)
                            scene_response = llm_client.generate_json(
                                system_prompt="你是一名擅长长篇小说分析的编辑，只返回 JSON 格式结果。",
                                user_prompt=scene_prompt
                            )
                            chapter_bar.update(1)
                            scene_analyses.append(CoreAnalysis(**scene_response["core"]))

                        aggregated_summary = "\n".join(
                            [f"场景 {i + 1}: {sa.summary}" for i, sa in enumerate(scene_analyses)]
                        )
                        aggregated_characters = []
                        for sa in scene_analyses:
                            aggregated_characters.extend(sa.characters)

                        core_analysis = CoreAnalysis(
                            summary=aggregated_summary,
                            emotional_tone="[综合语气] " + ", ".join({sa.emotional_tone for sa in scene_analyses}),
                            characters=aggregated_characters
                        )
                        analysis_content_context = aggregated_summary
                        tqdm.write("✓", end="")
                    else:
                        tqdm.write("  [核心...] ", end="")
                        user_prompt = core_prompt_template.replace("{{ title }}", raw_chapter.title)\
                            .replace("{{ content }}", raw_chapter.content)
                        response_data = llm_client.generate_json(
                            system_prompt="你是一名擅长长篇小说分析的编辑，只返回 JSON 格式结果。",
                            user_prompt=user_prompt
                        )
                        chapter_bar.update(1)
                        core_analysis = CoreAnalysis(**response_data["core"])
                        analysis_content_context = raw_chapter.content
                        tqdm.write("✓", end="")

                    tqdm.write(" -> 分析节奏...", end="")
                    pacing_user_prompt = pacing_prompt_template.replace("{{ title }}", raw_chapter.title)\
                        .replace("{{ summary }}", core_analysis.summary)\
                        .replace("{{ content }}", analysis_content_context)

                    pacing_response_data = llm_client.generate_json(
                        system_prompt="你是一名擅长长篇小说分析的编辑，只返回 JSON 格式结果。",
                        user_prompt=pacing_user_prompt
                    )
                    chapter_bar.update(1)
                    pacing_metrics = PacingMetrics(**pacing_response_data["pacing"])
                    tqdm.write(" [节奏✓]", end="")

                    analysis = ChapterAnalysis(
                        volume_id=volume,
                        chapter_number=raw_chapter.chapter_number if raw_chapter.chapter_number is not None else 0,
                        title=raw_chapter.title,
                        core=core_analysis,
                        pacing=pacing_metrics
                    )
                    chapter_repo.save(analysis)

                    tqdm.write(" -> 更新状态...", end="")
                    state_user_prompt = state_prompt_template.replace("{{ title }}", raw_chapter.title)\
                        .replace("{{ content }}", analysis_content_context)\
                        .replace("{{ previous_state }}", previous_state.model_dump_json(indent=2))

                    state_response_data = llm_client.generate_json(
                        system_prompt="你是一名专注长篇连载世界观整理的编辑，只返回 JSON 格式结果。",
                        user_prompt=state_user_prompt
                    )
                    chapter_bar.update(1)

                    if "updates" in state_response_data:
                        updates_data = state_response_data["updates"]
                        updates = StateUpdate(**updates_data)

                        new_state = previous_state.model_copy(deep=True)
                        new_state.apply_updates(updates, current_chapter_num)

                        state_repo.save(new_state)
                        tqdm.write(" [状态✓] -> 完成")
                    else:
                        tqdm.write(" [状态X] (LLM返回格式错误) -> 完成")

            except Exception as e:
                tqdm.write(f"  -> 失败 X: {e}")

    except IngestionError as e:
        click.echo(f"获取文件失败: {e}", err=True)
    except Exception as e:
        click.echo(f"遇到未预期的错误: {e}", err=True)
