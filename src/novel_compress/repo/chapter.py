from typing import Optional, List
from pymongo.collection import Collection
from pymongo import ASCENDING
from novel_compress.db import get_collection
from novel_compress.models import ChapterAnalysis

class ChapterRepo:
    def __init__(self):
        self.collection: Collection = get_collection("chapters")
        self._create_indexes()

    def _create_indexes(self):
        """创建必要的索引以确保查询性能和数据唯一性。"""
        # 确保同一卷中的章节号是唯一的
        self.collection.create_index(
            [("volume_id", ASCENDING), ("chapter_number", ASCENDING)],
            unique=True,
            name="volume_chapter_unique_idx"
        )

    def save(self, analysis: ChapterAnalysis) -> str:
        """保存或更新章节分析记录。
        使用 volume_id 和 chapter_number 作为唯一标识进行 upsert。
        """
        data = analysis.model_dump(by_alias=True, exclude_none=True)
        
        result = self.collection.update_one(
            {
                "volume_id": analysis.volume_id,
                "chapter_number": analysis.chapter_number
            },
            {"$set": data},
            upsert=True
        )
        
        return str(result.upserted_id) if result.upserted_id else "updated"

    def get(self, volume_id: str, chapter_number: int) -> Optional[ChapterAnalysis]:
        """根据卷 ID 和章节号获取章节分析记录。"""
        data = self.collection.find_one({
            "volume_id": volume_id,
            "chapter_number": chapter_number
        })
        
        if data:
            return ChapterAnalysis(**data)
        return None

    def list_by_volume(self, volume_id: str) -> List[ChapterAnalysis]:
        """获取指定卷的所有章节分析记录，按章节号排序。"""
        cursor = self.collection.find({"volume_id": volume_id}).sort("chapter_number", ASCENDING)
        return [ChapterAnalysis(**data) for data in cursor]