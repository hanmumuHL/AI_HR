"""
匹配 Pydantic 数据模型
"""

from typing import Optional, List
from pydantic import BaseModel, Field


class MatchRequest(BaseModel):
    candidate_id: Optional[str] = None
    job_id: Optional[str] = None
    job_ids: Optional[List[str]] = None
    top_k: int = Field(default=20, ge=1, le=100)


class MatchResultItem(BaseModel):
    candidate_id: str
    candidate_name: str
    total_score: float
    vector_score: Optional[float] = None
    graph_score: Optional[float] = None
    llm_score: Optional[float] = None
    reasoning: str = ""
    graph_path: Optional[dict] = None


class MatchResponse(BaseModel):
    job_id: str
    job_title: str
    results: List[MatchResultItem] = Field(default_factory=list)
    total_candidates: int = 0
    pipeline_info: dict = Field(default_factory=dict)
