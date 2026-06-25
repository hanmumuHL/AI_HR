"""
报表 API: 招聘数据聚合分析
"""

from fastapi import APIRouter, Depends
from loguru import logger

from app.core.security import get_current_user, require_leader, UserInfo
from app.models.report import ReportRequest, ReportResponse, ReportData

router = APIRouter()


@router.post("/generate", response_model=ReportResponse)
async def generate_report(
    req: ReportRequest,
    user: UserInfo = Depends(require_leader),
):
    """生成招聘报表 (Phase 4 实现)"""
    logger.info(f"📊 报表生成: time={req.time_range}, dims={req.dimensions}")

    # TODO Phase 4: SQL 聚合 + LLM 生成分析洞察

    return ReportResponse(
        time_range=req.time_range,
        generated_at="placeholder",
        data=ReportData(),
    )
