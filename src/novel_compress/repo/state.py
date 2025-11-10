from typing import Optional
from pymongo.collection import Collection
from pymongo import DESCENDING
from novel_compress.db import get_collection
from novel_compress.models import WorldState

class StateRepo:
    def __init__(self):
        self.collection: Collection = get_collection("world_states")
        self._create_indexes()

    def _create_indexes(self):
        """创建索引以确保快速检索最新状态。"""
        # 复合索引：按卷ID和章节号降序排列，用于快速找到“最近的前一章”状态
        self.collection.create_index(
            [("volume_id", DESCENDING), ("chapter_number", DESCENDING)],
            unique=True,
            name="volume_chapter_state_unique_idx"
        )

    def save(self, state: WorldState):
        """保存世界状态快照。"""
        data = state.model_dump(by_alias=True, exclude_none=True)
        self.collection.update_one(
            {
                "volume_id": state.volume_id,
                "chapter_number": state.chapter_number
            },
            {"$set": data},
            upsert=True
        )

    def get(self, volume_id: str, chapter_number: int) -> Optional[WorldState]:
        """获取特定章节结束时的确切世界状态。"""
        data = self.collection.find_one({
            "volume_id": volume_id,
            "chapter_number": chapter_number
        })
        if data:
            return WorldState(**data)
        return None

    def get_latest(self, volume_id: str, before_chapter: int) -> Optional[WorldState]:
        """获取指定章节之前的最新世界状态。
        用于在处理第 N 章时，获取第 N-1 章（或更早，如果中间有跳过）的状态。
        """
        data = self.collection.find_one(
            {
                "volume_id": volume_id,
                "chapter_number": {"$lt": before_chapter}
            },
            sort=[("chapter_number", DESCENDING)]
        )
        
        if data:
            return WorldState(**data)
        return None

    def get_last_for_volume(self, volume_id: str) -> Optional[WorldState]:
        """获取某一卷的最新世界状态快照（用于跨卷取得继承起点）。"""
        data = self.collection.find_one(
            {"volume_id": volume_id},
            sort=[("chapter_number", DESCENDING)]
        )
        if data:
            return WorldState(**data)
        return None
