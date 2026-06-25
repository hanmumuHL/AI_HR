"""
MySQL 数据库操作工具
"""

from typing import Optional, Dict, Any
from loguru import logger


async def get_candidate(candidate_id: str) -> Optional[Dict[str, Any]]:
    """从 MySQL 查询候选人 (TODO Phase 1)"""
    logger.debug(f"DB 查询候选人: {candidate_id}")
    # TODO: SQLAlchemy async query
    return None


async def insert_candidate(data: Dict[str, Any]) -> str:
    """向 MySQL 插入候选人 (TODO Phase 1)"""
    # TODO: SQLAlchemy async insert
    return data.get("id", "")
