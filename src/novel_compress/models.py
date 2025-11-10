from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class CharacterMotivation(BaseModel):
    """角色在特定章节中的动机分析。"""
    name: str = Field(..., description="角色名称")
    psychological_reason: str = Field(..., description="内在动机（为什么他们想要行动）")
    objective_reason: str = Field(..., description="外在客观条件（为什么他们能够行动）")

class CoreAnalysis(BaseModel):
    """章节的核心分析数据（强制性）。"""
    summary: str = Field(..., description="客观的事件摘要")
    emotional_tone: str = Field(..., description="情感基调，例如：'激动人心（上升）'，'舒缓（平稳）'")
    characters: List[CharacterMotivation] = Field(default_factory=list, description="本章活跃的主要角色列表")

class PacingMetrics(BaseModel):
    """节奏指标，用于量化情节和情感的进展。"""
    red_bar_score: int = Field(..., ge=-5, le=5, description="情节/命运进展评分 (-5 到 +5)")
    red_bar_evidence: str = Field(..., description="证明非零评分的具体事件")
    blue_bar_score: int = Field(..., ge=-5, le=5, description="情感/关系进展评分 (-5 到 +5)")
    blue_bar_evidence: str = Field(..., description="证明非零评分的具体互动")

class Extensions(BaseModel):
    """扩展分析数据（可选），仅在满足特定高阈值标准时出现。"""
    highlights: Optional[List[str]] = Field(default_factory=list, description="令人难忘的引用或场景")
    # 使用 Dict[str, Any] 作为占位符，稍后可以根据需要细化为具体的模型
    new_info: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="了解到的重要秘密/新信息")
    plot_events: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="情节设置（伏笔）或回报（解决）")

class ChapterAnalysis(BaseModel):
    """章节分析的完整记录，存储在数据库中的主要实体。"""
    volume_id: str = Field(default="default", description="卷 ID")
    chapter_number: int = Field(..., description="章节编号")
    title: str = Field(..., description="章节标题")
    core: CoreAnalysis
    pacing: PacingMetrics
    extensions: Optional[Extensions] = None

class Secret(BaseModel):
    """世界状态中的秘密/信息。"""
    fact: str = Field(..., description="事实内容")
    known_by: List[str] = Field(default_factory=list, description="知道这个秘密的角色列表")
    unknown_to: List[str] = Field(default_factory=list, description="不知道这个秘密的主要角色列表（可选）")

class PlotThread(BaseModel):
    """世界状态中的情节线。"""
    name: str = Field(..., description="情节线名称")
    status: str = Field(..., description="状态 (e.g., 'active', 'resolved', 'stalled')")
    start_chapter: int = Field(..., description="开始章节")
    end_chapter: Optional[int] = Field(None, description="结束章节")

class WorldState(BaseModel):
    """特定章节结束时的世界状态快照。"""
    volume_id: str = Field(..., description="卷 ID")
    chapter_number: int = Field(..., description="当前章节指针")
    # 使用字典来存储秘密，key 为秘密 ID，方便更新
    knowledge_base: Dict[str, Secret] = Field(default_factory=dict, description="当前活跃的秘密集合")
    active_plot_threads: List[PlotThread] = Field(default_factory=list, description="当前活跃的情节线列表")

    def apply_updates(self, updates: 'StateUpdate', new_chapter_number: int):
        """将增量更新应用到当前状态，并更新章节指针。"""
        self.chapter_number = new_chapter_number

        # 1. 应用秘密更新
        if updates.secrets:
            for secret_update in updates.secrets:
                # 如果是新秘密或更新已有秘密
                if secret_update.id not in self.knowledge_base:
                     self.knowledge_base[secret_update.id] = Secret(
                         fact=secret_update.fact or "未知事实",
                         known_by=secret_update.known_by,
                         unknown_to=secret_update.unknown_to
                     )
                else:
                    # 更新已有秘密
                    secret = self.knowledge_base[secret_update.id]
                    if secret_update.fact:
                        secret.fact = secret_update.fact
                    # 合并 known_by 列表，避免重复
                    secret.known_by = list(set(secret.known_by + secret_update.known_by))
                    # 从 unknown_to 中移除现在已经知道的角色
                    secret.unknown_to = [c for c in secret.unknown_to if c not in secret.known_by]
                    # 如果有新的 unknown_to (比较少见，但可能发生)，也添加进去
                    if secret_update.unknown_to:
                         secret.unknown_to = list(set(secret.unknown_to + secret_update.unknown_to))

        # 2. 应用情节线更新
        if updates.plot_threads:
            for thread_update in updates.plot_threads:
                # 查找是否已存在同名情节线
                existing_thread = next((t for t in self.active_plot_threads if t.name == thread_update.name), None)

                if thread_update.operation == "new":
                    if not existing_thread:
                        self.active_plot_threads.append(PlotThread(
                            name=thread_update.name,
                            status=thread_update.status,
                            start_chapter=new_chapter_number
                        ))
                elif thread_update.operation in ["update", "resolve"]:
                    if existing_thread:
                        existing_thread.status = thread_update.status
                        if thread_update.operation == "resolve":
                            existing_thread.end_chapter = new_chapter_number
                            # 可选：如果解决后就不再需要追踪，可以从 active_plot_threads 中移除
                            # 但为了保留历史记录，我们可能想保留它，或者移到另一个 'resolved_threads' 列表
                            # 暂时保留在 active 中，但状态为 resolved

class SecretUpdate(BaseModel):
    """LLM 返回的单个秘密更新。"""
    id: str
    fact: Optional[str] = None
    operation: str = Field(..., pattern="^(new|update)$")
    known_by: List[str] = Field(default_factory=list)
    unknown_to: List[str] = Field(default_factory=list)

class PlotThreadUpdate(BaseModel):
    """LLM 返回的单个情节线更新。"""
    name: str
    operation: str = Field(..., pattern="^(new|update|resolve)$")
    status: str
    end_chapter: Optional[int] = None

class StateUpdate(BaseModel):
    """LLM 返回的完整状态更新包。"""
    secrets: Optional[List[SecretUpdate]] = None
    plot_threads: Optional[List[PlotThreadUpdate]] = None