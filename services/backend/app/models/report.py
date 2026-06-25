"""
报表 Pydantic 数据模型
"""

from typing import Optional, List
from pydantic import BaseModel, Field


class ReportRequest(BaseModel):
    time_range: str = "30d"          # 7d / 30d / 90d / 1y
    dimensions: List[str] = Field(default_factory=lambda: ["funnel", "department", "efficiency"])


class FunnelData(BaseModel):
    stage: str
    count: int
    conversion_rate: float = 0.0


class ReportData(BaseModel):
    funnel: List[FunnelData] = Field(default_factory=list)
    department_distribution: dict = Field(default_factory=dict)
    avg_days_to_hire: float = 0.0
    offer_acceptance_rate: float = 0.0
    top_skills_in_demand: List[dict] = Field(default_factory=list)
    insights: str = ""


class ReportResponse(BaseModel):
    time_range: str
    generated_at: str
    data: ReportData
