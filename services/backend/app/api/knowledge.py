"""
知识图谱 API: 图谱搜索与探索
"""

from fastapi import APIRouter, Depends, Query

from app.core.security import get_current_user, UserInfo

router = APIRouter()


@router.get("/search")
async def search_graph(
    q: str = Query(..., description="搜索关键词"),
    entity_type: str = Query("all", description="Candidate | Job | Skill"),
    user: UserInfo = Depends(get_current_user),
):
    """图谱搜索"""
    return {"query": q, "type": entity_type, "message": "Phase 1 实现中"}


@router.get("/explore/{entity_id}")
async def explore_graph(
    entity_id: str,
    depth: int = Query(2, ge=1, le=4),
    user: UserInfo = Depends(get_current_user),
):
    """图谱探索（用于可视化）"""
    return {"entity_id": entity_id, "depth": depth, "message": "Phase 1 实现中"}
