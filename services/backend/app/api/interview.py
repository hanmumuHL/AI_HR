"""
面试 API: 出题 + 在线答题 + 评估
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger

from app.core.security import (
    get_current_user, require_hr, require_leader,
    decode_candidate_token, UserInfo,
)
from app.models.interview import (
    GenerateQuestionsRequest, GenerateQuestionsResponse,
    SubmitAnswersRequest, EvaluateResponse,
)

router = APIRouter()


# ══════════════════════════════════════════════════════════
# HR 端: 生成面试题
# ══════════════════════════════════════════════════════════

@router.post("/generate", response_model=GenerateQuestionsResponse)
async def generate_questions(
    req: GenerateQuestionsRequest,
    user: UserInfo = Depends(require_hr),
):
    """生成面试题 (Phase 3 实现)"""
    logger.info(f"💬 生成面试题: candidate={req.candidate_id}, round={req.round}")

    # TODO Phase 3:
    # 1. Neo4j Gap 分析
    # 2. DeepSeek 生成个性化面试题
    # 3. 创建 Interview 记录 + 生成临时 Token (一轮)

    return GenerateQuestionsResponse(
        interview_id="placeholder",
        questions=[],
        access_url=None,
    )


# ══════════════════════════════════════════════════════════
# 候选人端: 在线答题 (无需登录，用临时 Token)
# ══════════════════════════════════════════════════════════

@router.get("/candidate")
async def get_interview_for_candidate(
    token: str = Query(...),
):
    """候选人获取面试题"""
    payload = decode_candidate_token(token)
    # TODO: 查询 Interview，返回题目
    return {
        "interview_id": payload.interview_id,
        "message": "Phase 3 实现中",
    }


@router.post("/candidate/submit")
async def submit_answers(
    req: SubmitAnswersRequest,
    token: str = Query(...),
):
    """候选人提交答案"""
    payload = decode_candidate_token(token)
    logger.info(f"📝 候选人提交答案: interview={payload.interview_id}")

    # TODO Phase 3:
    # 1. 保存答案
    # 2. LLM 评估
    # 3. Token 失效

    return {"message": "Phase 3 实现中"}


# ══════════════════════════════════════════════════════════
# HR 端: 评估 (二轮线下 + 查阅一轮结果)
# ══════════════════════════════════════════════════════════

@router.post("/evaluate", response_model=EvaluateResponse)
async def evaluate_interview(
    interview_id: str,
    user: UserInfo = Depends(require_hr),
):
    """评估面试 (Phase 3 实现)"""
    # TODO Phase 3: LLM 评估打分
    return EvaluateResponse(
        interview_id=interview_id,
        total_score=0.0,
        evaluations=[],
        overall_feedback="Phase 3 实现中",
    )
