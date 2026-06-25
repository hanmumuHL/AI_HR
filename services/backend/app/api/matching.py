"""
匹配 API: 人岗匹配 — 三步 Pipeline
"""

import uuid
import json
from fastapi import APIRouter, Depends, HTTPException
from loguru import logger

from app.core.security import get_current_user, require_hr, UserInfo
from app.core.database import execute, fetch_one, fetch_all
from app.agents.matcher import match_candidates as run_match_pipeline
from app.models.match import MatchRequest, MatchResponse, MatchResultItem

router = APIRouter()


@router.post("/run", response_model=MatchResponse)
async def run_matching(
    req: MatchRequest,
    user: UserInfo = Depends(require_hr),
):
    """执行人岗匹配

    支持两种模式:
    1. 单一匹配: 指定 candidate_id + job_id
    2. 批量匹配: 指定 job_id (或 job_ids)，自动检索所有候选人
    """
    logger.info(f"🎯 匹配请求: candidate={req.candidate_id}, job={req.job_id}, jobs={req.job_ids}")

    job_ids = req.job_ids or ([req.job_id] if req.job_id else [])

    if not job_ids:
        # 无 job_id 指定则获取所有 open 岗位
        rows = await fetch_all("SELECT id FROM jobs WHERE status = 'open'")
        job_ids = [r["id"] for r in rows]

    if not job_ids:
        raise HTTPException(status_code=400, detail="没有可用的岗位")

    # 使用第一个 job_id 作为主匹配目标
    primary_job_id = job_ids[0]

    # 获取岗位信息
    job_row = await fetch_one(
        "SELECT id, title FROM jobs WHERE id = :id",
        {"id": primary_job_id},
    )
    if not job_row:
        raise HTTPException(status_code=404, detail=f"岗位不存在: {primary_job_id}")

    job_title = job_row.get("title", "")

    # 确定候选列表
    if req.candidate_id:
        candidate_ids = [req.candidate_id]
    else:
        candidate_ids = None  # 自动检索

    # 执行匹配 Pipeline
    results: list = await run_match_pipeline(
        job_id=primary_job_id,
        candidate_ids=candidate_ids,
        top_k=req.top_k,
    )

    # 转换为 MatchResultItem 列表
    match_items = []
    for r in results:
        if isinstance(r, MatchResultItem):
            match_items.append(r)
        elif isinstance(r, dict):
            match_items.append(MatchResultItem(**r))
        else:
            match_items.append(MatchResultItem(
                candidate_id=str(r),
                candidate_name="",
                total_score=0,
            ))

    # ── 持久化匹配记录到 match_history ──
    try:
        for item in match_items:
            await execute(
                """INSERT INTO match_history (id, candidate_id, job_id, score, vector_score, graph_score, llm_score, reasoning, graph_path)
                   VALUES (:id, :candidate_id, :job_id, :score, :vector_score, :graph_score, :llm_score, :reasoning, :graph_path)""",
                {
                    "id": uuid.uuid4().hex[:16],
                    "candidate_id": item.candidate_id,
                    "job_id": primary_job_id,
                    "score": item.total_score,
                    "vector_score": item.vector_score,
                    "graph_score": item.graph_score,
                    "llm_score": item.llm_score,
                    "reasoning": item.reasoning or "",
                    "graph_path": json.dumps(item.graph_path, ensure_ascii=False) if item.graph_path else None,
                },
            )
        logger.info(f"✅ 匹配记录已持久化: {len(match_items)} 条")
    except Exception as e:
        logger.warning(f"匹配记录持久化失败 (非致命): {e}")

    return MatchResponse(
        job_id=primary_job_id,
        job_title=job_title,
        results=match_items,
        total_candidates=len(match_items),
        pipeline_info={
            "pipeline": "向量粗筛 → 图谱精排 → LLM精排",
            "job_id": primary_job_id,
            "total_matched": len(match_items),
        },
    )


@router.get("/history/{job_id}")
async def get_match_history(
    job_id: str,
    user: UserInfo = Depends(get_current_user),
):
    """获取岗位的历史匹配记录"""
    rows = await fetch_all(
        """SELECT mh.*, c.name as candidate_name
           FROM match_history mh
           JOIN candidates c ON mh.candidate_id = c.id
           WHERE mh.job_id = :job_id
           ORDER BY mh.score DESC""",
        {"job_id": job_id},
    )

    return {
        "job_id": job_id,
        "matches": [
            {
                "id": r["id"],
                "candidate_id": r["candidate_id"],
                "candidate_name": r.get("candidate_name", ""),
                "score": float(r["score"]) if r.get("score") else 0,
                "vector_score": float(r["vector_score"]) if r.get("vector_score") else None,
                "graph_score": float(r["graph_score"]) if r.get("graph_score") else None,
                "llm_score": float(r["llm_score"]) if r.get("llm_score") else None,
                "reasoning": r.get("reasoning", ""),
                "created_at": str(r.get("created_at", "")),
            }
            for r in rows
        ],
        "total": len(rows),
    }


@router.get("/candidate/{candidate_id}")
async def get_candidate_matches(
    candidate_id: str,
    user: UserInfo = Depends(get_current_user),
):
    """获取候选人的所有匹配记录"""
    rows = await fetch_all(
        """SELECT mh.*, j.title as job_title
           FROM match_history mh
           JOIN jobs j ON mh.job_id = j.id
           WHERE mh.candidate_id = :candidate_id
           ORDER BY mh.score DESC""",
        {"candidate_id": candidate_id},
    )

    return {
        "candidate_id": candidate_id,
        "matches": [
            {
                "id": r["id"],
                "job_id": r["job_id"],
                "job_title": r.get("job_title", ""),
                "score": float(r["score"]) if r.get("score") else 0,
                "reasoning": r.get("reasoning", ""),
                "created_at": str(r.get("created_at", "")),
            }
            for r in rows
        ],
        "total": len(rows),
    }
