"""
沟通 API: 面试邀请/Offer/拒信文案生成 (Phase 1 仅框架)
"""

from fastapi import APIRouter, Depends

from app.core.security import get_current_user, require_hr, UserInfo

router = APIRouter()


@router.post("/generate")
async def generate_communication(
    candidate_id: str,
    job_id: str,
    comm_type: str = "interview_invite",
    language: str = "zh-CN",
    user: UserInfo = Depends(require_hr),
):
    """生成沟通文案 (Phase 4 实现)"""
    return {
        "message": f"沟通文案生成 Phase 4 实现中 (type={comm_type}, lang={language})",
    }
