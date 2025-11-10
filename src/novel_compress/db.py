import os
from typing import Optional
from pymongo import MongoClient
from pymongo.database import Database

# 默认的 MongoDB 连接 URI，可以通过环境变量覆盖
DEFAULT_MONGO_URI = "mongodb://localhost:27017/"
DEFAULT_DB_NAME = "novel_compressor"

class DBClient:
    _instance: Optional[MongoClient] = None

    @classmethod
    def get_client(cls) -> MongoClient:
        """获取 MongoDB 客户端单例。"""
        if cls._instance is None:
            uri = os.getenv("MONGO_URI", DEFAULT_MONGO_URI)
            cls._instance = MongoClient(uri)
        return cls._instance

    @classmethod
    def get_db(cls, db_name: Optional[str] = None) -> Database:
        """获取数据库实例。"""
        client = cls.get_client()
        name = db_name or os.getenv("MONGO_DB_NAME", DEFAULT_DB_NAME)
        return client[name]

def get_collection(collection_name: str):
    """获取指定集合的便捷函数。"""
    return DBClient.get_db()[collection_name]