"""
面试 Agent
Gap分析 + 面试题生成 + 答案评估
"""

from typing import List
from loguru import logger

from app.models.interview import InterviewQuestion, QuestionEvaluation


async def generate_questions(
    candidate_id: str,
    job_id: str,
    round_num: int,
    num_questions: int = 8,
) -> List[InterviewQuestion]:
    """生成面试题 (Phase 3 实现)

    1. Neo4j Gap 分析: 候选人技能 vs 岗位要求
    2. DeepSeek 生成个性化面试题
    3. Pydantic 校验
    """
    logger.info(f"💬 生成面试题: candidate={candidate_id}, round={round_num}")

    # TODO Phase 3
    return []


async def evaluate_answers(
    questions: List[InterviewQuestion],
    answers: List[str],
) -> List[QuestionEvaluation]:
    """评估答案 (Phase 3 实现)"""
    logger.info(f"📝 评估面试: {len(answers)} 道题")

    # TODO Phase 3: LLM 逐题打分
    return []
