"""
面试 Pydantic 数据模型
"""

from typing import Optional, List
from pydantic import BaseModel, Field


class InterviewQuestion(BaseModel):
    """面试题"""
    index: int
    question: str
    category: str                    # 技术能力/项目经验/软技能/英语
    focus_point: str = ""            # 考察点
    expected_answer: str = ""        # 参考答案要点
    scoring_criteria: dict = Field(default_factory=dict)  # 评分标准


class GenerateQuestionsRequest(BaseModel):
    candidate_id: str
    job_id: str
    round: int = Field(default=1, ge=1, le=2)
    mode: str = "online"             # online | offline
    num_questions: int = Field(default=8, ge=3, le=15)


class GenerateQuestionsResponse(BaseModel):
    interview_id: str
    questions: List[InterviewQuestion] = Field(default_factory=list)
    access_url: Optional[str] = None  # 一轮在线答题链接


class SubmitAnswer(BaseModel):
    question_index: int
    answer: str


class SubmitAnswersRequest(BaseModel):
    interview_id: str
    answers: List[SubmitAnswer] = Field(default_factory=list)


class QuestionEvaluation(BaseModel):
    question_index: int
    score: float
    feedback: str = ""


class EvaluateResponse(BaseModel):
    interview_id: str
    total_score: float
    evaluations: List[QuestionEvaluation] = Field(default_factory=list)
    overall_feedback: str = ""
    next_round_suggestion: str = ""
